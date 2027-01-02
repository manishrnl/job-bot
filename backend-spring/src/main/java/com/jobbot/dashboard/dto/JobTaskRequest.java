package com.jobbot.dashboard.dto;

import com.jobbot.dashboard.tasks.JobAction;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record JobTaskRequest(
    JobAction action,
    @Size(max = 300) String keywords,
    @Size(max = 2048) String url,
    @Size(max = 50000) String jobData,
    @Size(max = 120) String location,
    @Min(1) Integer limit,
    @Pattern(regexp = "^(30m|1h|6h|24h|3d|1w)?$", message = "Choose a supported posted-time filter.")
    String posted,
    boolean dryRun,
    boolean confirmSubmission,
    @Size(max = 300) String title,
    @Size(max = 300) String company,
    @Size(max = 50000) String description) {
  public JobTaskRequest(
      JobAction action,
      String keywords,
      String url,
      String location,
      Integer limit,
      String posted,
      boolean dryRun,
      boolean confirmSubmission) {
      this(action, keywords, url, "", location, limit, posted, dryRun, confirmSubmission, "", "", "");
  }

  public JobTaskRequest(
        JobAction action,
        String keywords,
        String url,
        String location,
        Integer limit,
        String posted,
        boolean dryRun,
        boolean confirmSubmission,
        String title,
        String company,
        String description) {
      this(action, keywords, url, description, location, limit, posted,
          dryRun, confirmSubmission, title, company, description);
  }
}
