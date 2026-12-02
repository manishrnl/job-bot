package com.jobbot.dashboard.dto;

import com.jobbot.dashboard.tasks.JobAction;
import java.util.List;

public record JobTaskResponse(
    String id,
    JobAction action,
    String command,
    String status,
    Integer exitCode,
    String startedAt,
    String finishedAt,
    List<String> logs) {}
