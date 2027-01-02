package com.jobbot.dashboard.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.Map;

public record CsvApplicationRow(
    String id,
    @JsonProperty("excel_row") int excelRow,
    Map<String, String> values,
    Map<String, String> links) {}
