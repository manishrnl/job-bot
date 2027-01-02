package com.jobbot.dashboard.dto;

import java.util.List;

public record CsvApplicationsResponse(
    List<String> headers,
    List<String> statuses,
    List<CsvApplicationRow> rows,
    int total,
    int page,
    int pageSize,
    int totalPages,
    String version) {}
