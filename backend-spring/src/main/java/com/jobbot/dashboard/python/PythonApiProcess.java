package com.jobbot.dashboard.python;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(name = "jobbot.python-api-enabled", havingValue = "true", matchIfMissing = true)
public class PythonApiProcess implements ApplicationRunner, DisposableBean {
  private final Path root;
  private final URI apiBase;
  private final HttpClient http = HttpClient.newBuilder()
      .connectTimeout(Duration.ofSeconds(2))
      .build();
  private Process ownedProcess;

  public PythonApiProcess(
      @Value("${jobbot.root:.}") String root,
      @Value("${jobbot.python-api-url}") String apiBase) {
    this.root = Path.of(root).toAbsolutePath().normalize();
    this.apiBase = URI.create(apiBase);
  }

  @Override
  public void run(ApplicationArguments args) throws Exception {
    if (isHealthy()) return;

    String executable = PythonExecutable.resolve(root);
    Path logDirectory = root.resolve("output").resolve("dashboard");
    Files.createDirectories(logDirectory);
    Path logFile = logDirectory.resolve("python-api.log");
    ProcessBuilder builder = new ProcessBuilder(
        List.of(executable, "-m", "jobbot.web"))
        .directory(root.toFile())
        .redirectErrorStream(true)
        .redirectOutput(ProcessBuilder.Redirect.appendTo(logFile.toFile()));
    builder.environment().put("PYTHONUTF8", "1");
    builder.environment().put("PYTHONUNBUFFERED", "1");
    ownedProcess = builder.start();

    for (int attempt = 0; attempt < 40; attempt++) {
      if (isHealthy()) return;
      if (!ownedProcess.isAlive()) {
        throw new IllegalStateException(
            "The JobBot Python API exited during startup. Check output/dashboard/python-api.log.");
      }
      Thread.sleep(500);
    }
    stopOwnedProcess();
    throw new IllegalStateException(
        "The JobBot Python API did not become ready at " + apiBase
            + ". Check output/dashboard/python-api.log.");
  }

  private boolean isHealthy() {
    try {
      HttpRequest request = HttpRequest.newBuilder(apiBase.resolve("/api/health"))
          .timeout(Duration.ofSeconds(2))
          .GET()
          .build();
      return http.send(request, HttpResponse.BodyHandlers.discarding()).statusCode() == 200;
    } catch (IOException error) {
      return false;
    } catch (InterruptedException error) {
      Thread.currentThread().interrupt();
      return false;
    }
  }

  @Override
  public void destroy() throws Exception {
    stopOwnedProcess();
  }

  private void stopOwnedProcess() throws InterruptedException {
    if (ownedProcess == null || !ownedProcess.isAlive()) return;
    ownedProcess.destroy();
    if (!ownedProcess.waitFor(Duration.ofSeconds(5).toMillis(), java.util.concurrent.TimeUnit.MILLISECONDS)) {
      ownedProcess.destroyForcibly();
      ownedProcess.waitFor();
    }
  }
}
