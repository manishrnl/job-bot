package com.jobbot.dashboard.controller;

import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/system")
public class LocalSystemController {
  private final ConfigurableApplicationContext context;

  public LocalSystemController(ConfigurableApplicationContext context) {
    this.context = context;
  }

  @PostMapping("/shutdown")
  public Map<String, Boolean> shutdown() {
    var scheduler = Executors.newSingleThreadScheduledExecutor(runnable -> {
      Thread thread = new Thread(runnable, "jobbot-shutdown");
      thread.setDaemon(true);
      return thread;
    });
    scheduler.schedule(() -> {
      try {
        context.close();
      } finally {
        scheduler.shutdown();
      }
    }, 350, TimeUnit.MILLISECONDS);
    return Map.of("ok", true);
  }
}
