package com.jobbot.dashboard.python;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class PythonExecutable {
  private PythonExecutable() {}

  public static String resolve(Path root) {
    List<Path> candidates = List.of(
        root.resolve(".venv").resolve("Scripts").resolve("python.exe"),
        root.resolve(".venv").resolve("bin").resolve("python"),
        root.resolve(".venv").resolve("bin").resolve("python3"));
    return candidates.stream()
        .filter(Files::isRegularFile)
        .findFirst()
        .map(Path::toString)
        .orElseGet(() -> System.getProperty("os.name").toLowerCase().contains("win")
            ? "python"
            : "python3");
  }
}
