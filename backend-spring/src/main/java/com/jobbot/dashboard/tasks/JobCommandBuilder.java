package com.jobbot.dashboard.tasks;

import com.jobbot.dashboard.dto.JobTaskRequest;
import com.jobbot.dashboard.python.PythonExecutable;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class JobCommandBuilder {
  private static final List<String> GOOGLE_POSTED_FILTERS = List.of("1h", "24h", "1w");
  private final Path root;

  public JobCommandBuilder(@Value("${jobbot.root:.}") String root) {
    this.root = Path.of(root).toAbsolutePath().normalize();
  }

  public List<String> build(JobTaskRequest request) {
    if (request.action() == null) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose a JobBot action.");
    }
    Path script = root.resolve("jobbot.py");
    if (!Files.isRegularFile(script)) {
      throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "jobbot.py was not found in the workspace.");
    }

    String executable = PythonExecutable.resolve(root);
    List<String> command = new ArrayList<>(List.of(executable, script.toString()));

    switch (request.action()) {
      case LINKEDIN_LOGIN -> command.addAll(List.of("login", "linkedin"));
      case BUILD_RESUME -> {
        String role = request.keywords() == null ? "" : request.keywords().trim();
        String title = request.title() == null ? "" : request.title().trim();
        String company = request.company() == null ? "" : request.company().trim();
        String description = request.description() == null ? "" : request.description().trim();
        String url = request.url() == null ? "" : request.url().trim();
        if (!url.isBlank()) {
          validateJobUrl(url);
          command.addAll(List.of("prepare", "--url", url));
          if (!title.isBlank()) command.addAll(List.of("--title", title));
          if (!company.isBlank()) command.addAll(List.of("--company", company));
          if (!description.isBlank()) command.addAll(List.of("--jd-text", description));
        } else {
          command.add("build");
          if (!role.isBlank()) command.addAll(List.of("--role", role));
        }
      }
      case PREPARE_CSV_BATCH -> command.addAll(List.of(
          "batch-csv",
          "--csv",
          root.resolve("data").resolve("Jobs.csv").toString()));
      case LINKEDIN_SEARCH, LINKEDIN_APPLY -> addLinkedInSearch(command, request);
      case GOOGLE_JOBS -> {
        if (splitKeywords(request.keywords()).stream().anyMatch(this::isHttpUrl)) {
          throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST,
              "A job URL is not a Google Jobs search keyword. Select the job-URL resume workflow instead.");
        }
        if (!request.dryRun()
            && request.posted() != null && !request.posted().isBlank()
            && !GOOGLE_POSTED_FILTERS.contains(request.posted())) {
          throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST, "Google Jobs supports 1h, 24h, or 1w posted-time filters.");
        }
        addSearch(command, request, "google", request.dryRun());
      }
    }
    return List.copyOf(command);
  }

  private void validateJobUrl(String value) {
    if (!isHttpUrl(value)) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Job URL must be a valid http or https URL.");
    }
  }

  private boolean isHttpUrl(String value) {
    try {
      URI uri = URI.create(value);
      return ("http".equalsIgnoreCase(uri.getScheme()) || "https".equalsIgnoreCase(uri.getScheme()))
          && uri.getHost() != null && !uri.getHost().isBlank();
    } catch (IllegalArgumentException ex) {
      return false;
    }
  }

  public String display(List<String> command) {
    List<String> visible = command.subList(Math.min(2, command.size()), command.size());
    return "jb " + String.join(" ", visible.stream().map(this::quote).toList());
  }

  private void addSearch(List<String> command, JobTaskRequest request, String platform, boolean dryRun) {
    List<String> keywords = splitKeywords(request.keywords());
    String posted = request.posted() == null ? "" : request.posted().trim();
    if (platform.equals("google") && !posted.isBlank() && !GOOGLE_POSTED_FILTERS.contains(posted)) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Google Jobs supports 1h, 24h, or 1w posted-time filters.");
    }
    command.addAll(List.of("apply", platform));
    if (!keywords.isEmpty()) {
      command.add("--keywords");
      command.addAll(keywords);
    }
    String location = request.location() == null ? "" : request.location().trim();
    if (!location.isBlank()) command.addAll(List.of("--location", location));
    if (request.limit() != null) {
      command.addAll(List.of("--limit", Integer.toString(request.limit())));
    }
    if (!posted.isBlank()) command.addAll(List.of("--posted", posted));
    if (dryRun) command.add("--dry-run");
  }

  private void addLinkedInSearch(List<String> command, JobTaskRequest request) {
    if (!request.dryRun() && !request.confirmSubmission()) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Confirm live LinkedIn submissions before starting.");
    }
    addSearch(command, request, "linkedin", request.dryRun());
    if (!request.dryRun()) command.add("--live");
  }

  private List<String> splitKeywords(String value) {
    if (value == null || value.isBlank()) return List.of();
    return Arrays.stream(value.split(","))
        .map(String::trim)
        .filter(term -> !term.isEmpty())
        .toList();
  }

  private String quote(String value) {
    return value.chars().anyMatch(Character::isWhitespace)
        || value.regionMatches(true, 0, "http://", 0, 7)
        || value.regionMatches(true, 0, "https://", 0, 8)
        ? "\"" + value.replace("\"", "\\\"") + "\""
        : value;
  }
}
