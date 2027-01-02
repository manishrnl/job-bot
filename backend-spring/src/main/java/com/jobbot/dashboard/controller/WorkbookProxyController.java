package com.jobbot.dashboard.controller;

import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class WorkbookProxyController {
  private final URI apiBase;
  private final HttpClient http = HttpClient.newBuilder()
      .connectTimeout(Duration.ofSeconds(3))
      .build();

  public WorkbookProxyController(@Value("${jobbot.python-api-url}") String apiBase) {
    this.apiBase = URI.create(apiBase);
  }

  @GetMapping({"/health", "/dashboard", "/applications", "/csv-applications", "/resume"})
  public ResponseEntity<byte[]> get(HttpServletRequest request) {
    return proxy(request, null);
  }

  @PatchMapping("/applications/status")
  public ResponseEntity<byte[]> updateStatus(
      HttpServletRequest request, @RequestBody byte[] body) {
    return proxy(request, body);
  }

  @PostMapping("/delete-na-resume-column")
  public ResponseEntity<byte[]> deleteNAResumeRows(HttpServletRequest request) {
    return proxyPost(request);
  }

  @PostMapping("/csv-applications/row/delete")
  public ResponseEntity<byte[]> deleteCSVRow(
      HttpServletRequest request, @RequestBody byte[] body) {
    return proxyPostBody(request, body);
  }

  private ResponseEntity<byte[]> proxyPostBody(HttpServletRequest request, byte[] body) {
    String target = apiBase.toString() + request.getRequestURI();
    String query = request.getQueryString();
    if (query != null && !query.isBlank()) target += "?" + query;
    try {
      HttpRequest httpRequest = HttpRequest.newBuilder(URI.create(target))
          .timeout(Duration.ofSeconds(45))
          .header(HttpHeaders.ORIGIN, apiBase.getScheme() + "://" + apiBase.getAuthority())
          .header(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
          .POST(HttpRequest.BodyPublishers.ofByteArray(body))
          .build();
      HttpResponse<byte[]> response = http.send(httpRequest, HttpResponse.BodyHandlers.ofByteArray());
      ResponseEntity.BodyBuilder result = ResponseEntity.status(response.statusCode());
      response.headers().firstValue(HttpHeaders.CONTENT_TYPE)
          .ifPresent(value -> result.header(HttpHeaders.CONTENT_TYPE, value));
      return result.body(response.body());
    } catch (IOException error) {
      return unavailable("The Python workbook service could not be reached.");
    } catch (InterruptedException error) {
      Thread.currentThread().interrupt();
      return unavailable("The workbook request was interrupted.");
    }
  }

  private ResponseEntity<byte[]> proxyPost(HttpServletRequest request) {
    String target = apiBase.toString() + request.getRequestURI();
    String query = request.getQueryString();
    if (query != null && !query.isBlank()) target += "?" + query;
    try {
      HttpRequest httpRequest = HttpRequest.newBuilder(URI.create(target))
          .timeout(Duration.ofSeconds(45))
          .header(HttpHeaders.ORIGIN, apiBase.getScheme() + "://" + apiBase.getAuthority())
          .POST(HttpRequest.BodyPublishers.noBody())
          .build();
      HttpResponse<byte[]> response = http.send(httpRequest, HttpResponse.BodyHandlers.ofByteArray());
      ResponseEntity.BodyBuilder result = ResponseEntity.status(response.statusCode());
      response.headers().firstValue(HttpHeaders.CONTENT_TYPE)
          .ifPresent(value -> result.header(HttpHeaders.CONTENT_TYPE, value));
      response.headers().firstValue(HttpHeaders.CACHE_CONTROL)
          .ifPresent(value -> result.header(HttpHeaders.CACHE_CONTROL, value));
      return result.body(response.body());
    } catch (IOException error) {
      return unavailable("The Python workbook service could not be reached.");
    } catch (InterruptedException error) {
      Thread.currentThread().interrupt();
      return unavailable("The workbook request was interrupted.");
    }
  }

  private ResponseEntity<byte[]> proxy(HttpServletRequest request, byte[] body) {
    String target = apiBase.toString() + request.getRequestURI();
    String query = request.getQueryString();
    if (query != null && !query.isBlank()) target += "?" + query;
    try {
      HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(target))
          .timeout(Duration.ofSeconds(45));
      builder.header(HttpHeaders.ORIGIN, apiBase.getScheme() + "://" + apiBase.getAuthority());
      if (body == null) {
        builder.GET();
      } else {
        builder.header(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
            .method("PATCH", HttpRequest.BodyPublishers.ofByteArray(body));
      }
      HttpResponse<byte[]> response = http.send(builder.build(), HttpResponse.BodyHandlers.ofByteArray());
      ResponseEntity.BodyBuilder result = ResponseEntity.status(response.statusCode());
      response.headers().firstValue(HttpHeaders.CONTENT_TYPE)
          .ifPresent(value -> result.header(HttpHeaders.CONTENT_TYPE, value));
      response.headers().firstValue(HttpHeaders.CACHE_CONTROL)
          .ifPresent(value -> result.header(HttpHeaders.CACHE_CONTROL, value));
      return result.body(response.body());
    } catch (IOException error) {
      return unavailable("The Python workbook service could not be reached.");
    } catch (InterruptedException error) {
      Thread.currentThread().interrupt();
      return unavailable("The workbook request was interrupted.");
    }
  }

  private ResponseEntity<byte[]> unavailable(String message) {
    String json = "{\"error\":\"" + message + "\"}";
    return ResponseEntity.status(503)
        .contentType(MediaType.APPLICATION_JSON)
        .body(json.getBytes(StandardCharsets.UTF_8));
  }
}
