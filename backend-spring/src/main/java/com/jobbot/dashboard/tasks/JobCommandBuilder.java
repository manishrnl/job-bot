package com.jobbot.dashboard.tasks;

import com.jobbot.dashboard.dto.JobTaskRequest;
import com.jobbot.dashboard.python.PythonExecutable;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class JobCommandBuilder {
  private static final List<String> GOOGLE_POSTED_FILTERS = List.of("1h", "24h", "1w");
  private static final Pattern JOB_TITLE_PATTERN =
      Pattern.compile("(?im)^\\s*(?:job\\s*title|title|role)\\s*[:=-]\\s*(.+?)\\s*$");
  private static final Pattern COMPANY_PATTERN =
      Pattern.compile("(?im)^\\s*(?:company|employer|organization)\\s*[:=-]\\s*(.+?)\\s*$");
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
        String url = request.url() == null ? "" : request.url().trim();
        if (url.isBlank()) {
          throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST, "Job URL is required to build a tailored resume.");
        }
        validateJobUrl(url);
        command.addAll(List.of("prepare", "--url", url));

        String title = request.title() == null ? "" : request.title().trim();
        String company = request.company() == null ? "" : request.company().trim();
        String jobData = request.jobData() == null ? "" : request.jobData().trim();
        String description = request.description() == null ? "" : request.description().trim();
        if (jobData.isBlank()) jobData = description;
        if (title.isBlank()) title = extractJobLabel(jobData, JOB_TITLE_PATTERN);
        if (company.isBlank()) company = extractJobLabel(jobData, COMPANY_PATTERN);
        if (!title.isBlank()) command.addAll(List.of("--title", title));
        if (!company.isBlank()) command.addAll(List.of("--company", company));
        if (!jobData.isBlank()) command.addAll(List.of("--jd-text", jobData));
      }
      case BUILD_RESUME_URL_JD -> {
        String url = request.url() == null ? "" : request.url().trim();
        String jobData = request.jobData() == null ? "" : request.jobData().trim();
        if (url.isBlank()) throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Job URL is required for URL plus job-description mode.");
        if (jobData.isBlank()) throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Job description is required for URL plus job-description mode.");
        validateJobUrl(url);
        command.addAll(List.of("prepare", "--url", url));
        String title = request.title() == null ? "" : request.title().trim();
        String company = request.company() == null ? "" : request.company().trim();
        title = title.isBlank() ? extractJobLabel(jobData, JOB_TITLE_PATTERN) : title;
        company = company.isBlank() ? extractJobLabel(jobData, COMPANY_PATTERN) : company;
        if (!title.isBlank()) command.addAll(List.of("--title", title));
        if (!company.isBlank()) command.addAll(List.of("--company", company));
        command.addAll(List.of("--jd-text", jobData));
      }
      case BUILD_RESUME_JD -> {
        String jobData = request.jobData() == null ? "" : request.jobData().trim();
        if (jobData.isBlank()) throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Job description is required for job-description-only mode.");
        String title = request.title() == null ? "" : request.title().trim();
        String company = request.company() == null ? "" : request.company().trim();
        title = title.isBlank() ? extractJobLabel(jobData, JOB_TITLE_PATTERN) : title;
        company = company.isBlank() ? extractJobLabel(jobData, COMPANY_PATTERN) : company;
        command.add("prepare");
        if (!title.isBlank()) command.addAll(List.of("--title", title));
        if (!company.isBlank()) command.addAll(List.of("--company", company));
        command.addAll(List.of("--jd-text", jobData));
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

  private String extractJobLabel(String jobData, Pattern pattern) {
    if (jobData == null || jobData.isBlank()) return "";
    Matcher matcher = pattern.matcher(jobData);
    return matcher.find() ? matcher.group(1).trim() : "";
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
