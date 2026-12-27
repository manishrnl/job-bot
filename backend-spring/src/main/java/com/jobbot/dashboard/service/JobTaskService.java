package com.jobbot.dashboard.service;

import com.jobbot.dashboard.dto.JobTaskRequest;
import com.jobbot.dashboard.dto.JobTaskResponse;
import com.jobbot.dashboard.tasks.JobAction;
import com.jobbot.dashboard.tasks.JobCommandBuilder;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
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
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class JobTaskService {
  private static final int MAX_LOG_LINES = 2000;
  private final Path root;
  private final Path historyRoot;
  private final JobCommandBuilder commandBuilder;
  private final ObjectMapper objectMapper;
  private final URI apiBase;
  private final HttpClient http = HttpClient.newBuilder()
      .connectTimeout(java.time.Duration.ofSeconds(3))
      .build();
  private final ExecutorService executor = Executors.newSingleThreadExecutor(runnable -> {
    Thread thread = new Thread(runnable, "jobbot-task-runner");
    thread.setDaemon(true);
    return thread;
  });
  private final Map<String, TaskState> tasks = new java.util.LinkedHashMap<>();
  private final AtomicReference<String> activeTaskId = new AtomicReference<>();

  public JobTaskService(
      JobCommandBuilder commandBuilder,
      @Value("${jobbot.root:.}") String root,
      @Value("${jobbot.python-api-url}") String apiBase,
      ObjectMapper objectMapper) {
    this.commandBuilder = commandBuilder;
    this.root = Path.of(root).toAbsolutePath().normalize();
    this.historyRoot = this.root.resolve("output").resolve("run-history");
    this.apiBase = URI.create(apiBase);
    this.objectMapper = objectMapper;
    loadHistory();
  }

  public JobTaskResponse start(JobTaskRequest request) {
    List<String> command = commandBuilder.build(request);
    String id = UUID.randomUUID().toString();
    if (!activeTaskId.compareAndSet(null, id)) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "A JobBot task is already running.");
    }
    TaskState task = new TaskState(id, request.action(), commandBuilder.display(command),
        createHistoryDirectory(id));
    synchronized (tasks) {
      tasks.put(id, task);
    }
    task.status = "QUEUED";
    task.startedAt = null;
    task.finishedAt = null;
    writeHistory(task);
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
    writeHistory(task);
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
      writeHistory(task);
    } else if (!process.isAlive()) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "This task has already finished.");
    } else {
      task.status = "CANCELLING";
      stopProcessTree(process);
      writeHistory(task);
    }
    return snapshot(task);
  }

  private Path createHistoryDirectory(String id) {
    String timestamp = Instant.now().toString()
        .replace(":", "-")
        .replace(".", "-");
    Path directory = historyRoot.resolve(timestamp + "-" + id.substring(0, 8));
    try {
      Files.createDirectories(directory);
    } catch (IOException error) {
      throw new IllegalStateException("Could not create JobBot run-history directory.", error);
    }
    return directory;
  }

  private void writeHistory(TaskState task) {
    if (task.runDirectory == null) return;
    try {
      JobTaskResponse response = snapshot(task);
      objectMapper.writerWithDefaultPrettyPrinter()
          .writeValue(task.runDirectory.resolve("details.json").toFile(), response);
      Files.writeString(
          task.runDirectory.resolve("terminal.log"),
          String.join(System.lineSeparator(), task.logs),
          StandardCharsets.UTF_8);
    } catch (IOException error) {
      task.addLog("Could not persist run history: " + error.getMessage());
    }
  }

  private void writeTrackerSnapshot(TaskState task) {
    if (task.runDirectory == null) return;
    try {
      HttpRequest request = HttpRequest.newBuilder(
              apiBase.resolve("/api/applications?page=1&page_size=10000"))
          .GET()
          .timeout(java.time.Duration.ofSeconds(10))
          .build();
      HttpResponse<String> response = http.send(request, HttpResponse.BodyHandlers.ofString());
      Files.writeString(
          task.runDirectory.resolve("tracker.json"),
          response.body(),
          StandardCharsets.UTF_8);
    } catch (IOException | InterruptedException error) {
      if (error instanceof InterruptedException) Thread.currentThread().interrupt();
    }
  }

  private void loadHistory() {
    try {
      Files.createDirectories(historyRoot);
      try (java.util.stream.Stream<Path> directories = Files.list(historyRoot)) {
        directories
            .filter(Files::isDirectory)
            .sorted(java.util.Comparator.reverseOrder())
            .forEach(directory -> {
              Path details = directory.resolve("details.json");
              if (!Files.isRegularFile(details)) return;
              try {
                JobTaskResponse response = objectMapper.readValue(details.toFile(), JobTaskResponse.class);
                TaskState task = new TaskState(
                    response.id(),
                    response.action(),
                    response.command(),
                    directory);
                task.status = response.status();
                task.exitCode = response.exitCode();
                task.startedAt = response.startedAt();
                task.finishedAt = response.finishedAt();
                for (String line : response.logs()) task.addLog(line);
                synchronized (tasks) {
                  tasks.put(task.id, task);
                }
              } catch (IOException ignored) {
                // Ignore malformed or partially written run-history files.
              }
            });
      }
    } catch (IOException error) {
      // Run history is optional and must not prevent Bot Studio startup.
    }
  }

  private void execute(TaskState task, List<String> command) {
    if (task.cancelRequested) {
      task.status = "CANCELLED";
      task.finishedAt = java.time.Instant.now().toString();
      activeTaskId.compareAndSet(task.id, null);
      writeHistory(task);
      return;
    }
    task.status = "STARTING";
    task.startedAt = java.time.Instant.now().toString();
    writeHistory(task);
    try {
      ProcessBuilder builder = new ProcessBuilder(command)
          .directory(root.toFile())
          .redirectErrorStream(true);
      builder.environment().put("PYTHONUTF8", "1");
      builder.environment().put("PYTHONUNBUFFERED", "1");
      builder.environment().put("JOBBOT_CONSOLE_WIDTH", "5000");
      builder.environment().put("COLUMNS", "5000");
      Process process = builder.start();
      task.process = process;
      if (task.cancelRequested) stopProcessTree(process);
      else task.status = "RUNNING";
      writeHistory(task);
      try (BufferedReader reader = new BufferedReader(
          new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
        String line;
        while ((line = reader.readLine()) != null) {
          task.addLog(line);
          writeHistory(task);
        }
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
      writeTrackerSnapshot(task);
      writeHistory(task);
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
    private final Path runDirectory;
    private final Deque<String> logs = new ArrayDeque<>();
    private volatile String status = "QUEUED";
    private volatile Integer exitCode;
    private volatile String startedAt;
    private volatile String finishedAt;
    private volatile Process process;
    private volatile boolean cancelRequested;

    private TaskState(String id, JobAction action, String displayCommand) {
      this(id, action, displayCommand, null);
    }

    private TaskState(String id, JobAction action, String displayCommand, Path runDirectory) {
      this.id = id;
      this.action = action;
      this.displayCommand = displayCommand;
      this.runDirectory = runDirectory;
    }

    private synchronized void addLog(String line) {
      logs.addLast(line);
      while (logs.size() > MAX_LOG_LINES) logs.removeFirst();
    }
  }
}
