package com.jobbot.dashboard.service;

import com.jobbot.dashboard.dto.JobTaskRequest;
import com.jobbot.dashboard.dto.JobTaskResponse;
import com.jobbot.dashboard.tasks.JobAction;
import com.jobbot.dashboard.tasks.JobCommandBuilder;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class JobTaskService {
  private static final int MAX_LOG_LINES = 500;
  private static final int MAX_HISTORY = 20;
  private final Path root;
  private final JobCommandBuilder commandBuilder;
  private final ExecutorService executor = Executors.newSingleThreadExecutor(runnable -> {
    Thread thread = new Thread(runnable, "jobbot-task-runner");
    thread.setDaemon(true);
    return thread;
  });
  private final Map<String, TaskState> tasks = new java.util.LinkedHashMap<>();
  private final AtomicReference<String> activeTaskId = new AtomicReference<>();

  public JobTaskService(
      JobCommandBuilder commandBuilder,
      @Value("${jobbot.root:.}") String root) {
    this.commandBuilder = commandBuilder;
    this.root = Path.of(root).toAbsolutePath().normalize();
  }

  public JobTaskResponse start(JobTaskRequest request) {
    List<String> command = commandBuilder.build(request);
    String id = UUID.randomUUID().toString();
    if (!activeTaskId.compareAndSet(null, id)) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "A JobBot task is already running.");
    }
    TaskState task = new TaskState(id, request.action(), commandBuilder.display(command));
    synchronized (tasks) {
      tasks.put(id, task);
      while (tasks.size() > MAX_HISTORY) {
        String oldest = tasks.keySet().iterator().next();
        if (oldest.equals(activeTaskId.get())) break;
        tasks.remove(oldest);
      }
    }
    executor.submit(() -> execute(task, command));
    return snapshot(task);
  }

  public List<JobTaskResponse> list() {
    synchronized (tasks) {
      return tasks.values().stream().map(this::snapshot).toList();
    }
  }

  public JobTaskResponse get(String id) {
    synchronized (tasks) {
      TaskState task = tasks.get(id);
      if (task == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Task was not found.");
      return snapshot(task);
    }
  }

  public JobTaskResponse completeLogin(String id) {
    TaskState task = find(id);
    if (task.action != JobAction.LINKEDIN_LOGIN) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "This task is not a LinkedIn sign-in.");
    }
    Process process = task.process;
    if (process == null || !process.isAlive()) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "The sign-in task is no longer running.");
    }
    try {
      process.getOutputStream().write(System.lineSeparator().getBytes(StandardCharsets.UTF_8));
      process.getOutputStream().flush();
    } catch (IOException error) {
      throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "Could not finish the sign-in task.", error);
    }
    task.addLog("Sign-in completion confirmed in the browser.");
    return snapshot(task);
  }

  public JobTaskResponse cancel(String id) {
    TaskState task = find(id);
    Process process = task.process;
    if (process == null) {
      if (List.of("QUEUED", "STARTING", "RUNNING").contains(task.status)) {
        task.cancelRequested = true;
        task.status = "CANCELLING";
      } else {
        throw new ResponseStatusException(HttpStatus.CONFLICT, "This task has already finished.");
      }
    } else if (!process.isAlive()) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "This task has already finished.");
    } else {
      task.status = "CANCELLING";
      stopProcessTree(process);
    }
    return snapshot(task);
  }

  private void execute(TaskState task, List<String> command) {
    if (task.cancelRequested) {
      task.status = "CANCELLED";
      task.finishedAt = java.time.Instant.now().toString();
      activeTaskId.compareAndSet(task.id, null);
      return;
    }
    task.status = "STARTING";
    task.startedAt = java.time.Instant.now().toString();
    try {
      ProcessBuilder builder = new ProcessBuilder(command)
          .directory(root.toFile())
          .redirectErrorStream(true);
      builder.environment().put("PYTHONUTF8", "1");
      builder.environment().put("PYTHONUNBUFFERED", "1");
      Process process = builder.start();
      task.process = process;
      if (task.cancelRequested) stopProcessTree(process);
      else task.status = "RUNNING";
      try (BufferedReader reader = new BufferedReader(
          new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
        String line;
        while ((line = reader.readLine()) != null) task.addLog(line);
      }
      int exitCode = process.waitFor();
      task.exitCode = exitCode;
      task.status = "CANCELLING".equals(task.status) || task.cancelRequested
          ? "CANCELLED"
          : exitCode == 0 ? "SUCCEEDED" : "FAILED";
      if (exitCode != 0 && !task.cancelRequested) {
        task.addLog("JobBot exited with code " + exitCode + ".");
      }
    } catch (IOException error) {
      task.status = "FAILED";
      task.addLog("Could not start JobBot: " + error.getMessage());
    } catch (InterruptedException error) {
      Thread.currentThread().interrupt();
      task.status = "CANCELLED";
      task.addLog("Task runner was interrupted.");
    } finally {
      task.finishedAt = java.time.Instant.now().toString();
      task.process = null;
      activeTaskId.compareAndSet(task.id, null);
    }
  }

  private TaskState find(String id) {
    synchronized (tasks) {
      TaskState task = tasks.get(id);
      if (task == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Task was not found.");
      return task;
    }
  }

  private JobTaskResponse snapshot(TaskState task) {
    synchronized (task) {
      return new JobTaskResponse(task.id, task.action, task.displayCommand, task.status, task.exitCode,
          task.startedAt, task.finishedAt, List.copyOf(task.logs));
    }
  }

  @PreDestroy
  public void shutdown() {
    String id = activeTaskId.get();
    if (id != null) {
      TaskState task;
      synchronized (tasks) {
        task = tasks.get(id);
      }
      if (task != null && task.process != null) stopProcessTree(task.process);
    }
    executor.shutdownNow();
    try {
      executor.awaitTermination(5, TimeUnit.SECONDS);
    } catch (InterruptedException error) {
      Thread.currentThread().interrupt();
    }
  }

  private void stopProcessTree(Process process) {
    process.toHandle().descendants().forEach(ProcessHandle::destroyForcibly);
    process.destroy();
  }

  private static final class TaskState {
    private final String id;
    private final JobAction action;
    private final String displayCommand;
    private final Deque<String> logs = new ArrayDeque<>();
    private volatile String status = "QUEUED";
    private volatile Integer exitCode;
    private volatile String startedAt;
    private volatile String finishedAt;
    private volatile Process process;
    private volatile boolean cancelRequested;

    private TaskState(String id, JobAction action, String displayCommand) {
      this.id = id;
      this.action = action;
      this.displayCommand = displayCommand;
    }

    private synchronized void addLog(String line) {
      logs.addLast(line);
      while (logs.size() > MAX_LOG_LINES) logs.removeFirst();
    }
  }
}
