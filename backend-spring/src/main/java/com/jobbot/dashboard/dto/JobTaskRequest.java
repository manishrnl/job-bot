package com.jobbot.dashboard.dto;

import com.jobbot.dashboard.tasks.JobAction;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record JobTaskRequest(
    JobAction action,
    @Size(max = 300) String keywords,
    @Size(max = 120) String location,
    @Min(1) @Max(25) Integer limit,
    @Pattern(regexp = "^(30m|1h|6h|24h|3d|1w)?$", message = "Choose a supported posted-time filter.")
    String posted,
    boolean dryRun,
    boolean confirmSubmission,
    boolean prepareDocuments) {}
