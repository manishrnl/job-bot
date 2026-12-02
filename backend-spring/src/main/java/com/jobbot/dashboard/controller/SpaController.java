package com.jobbot.dashboard.controller;

import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class SpaController {
  private final Path index;

  public SpaController(@Value("${jobbot.root:.}") String root) {
    index = Path.of(root).toAbsolutePath().normalize()
        .resolve("frontend-react-web-pages").resolve("dist").resolve("index.html");
  }

  @GetMapping({"/", "/overview", "/applications", "/jobbot", "/settings"})
  public Resource app() {
    if (!Files.isRegularFile(index)) {
      throw new ResponseStatusException(
          HttpStatus.SERVICE_UNAVAILABLE, "Frontend build is missing. Run Start JobBot.cmd.");
    }
    return new FileSystemResource(index);
  }
}
