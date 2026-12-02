package com.jobbot.dashboard.controller;

import com.jobbot.dashboard.dto.JobTaskRequest;
import com.jobbot.dashboard.dto.JobTaskResponse;
import com.jobbot.dashboard.service.JobTaskService;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tasks")
public class JobTaskController {
  private final JobTaskService tasks;

  public JobTaskController(JobTaskService tasks) {
    this.tasks = tasks;
  }

  @GetMapping
  public List<JobTaskResponse> list() {
    return tasks.list();
  }

  @PostMapping
  public JobTaskResponse start(@Valid @RequestBody JobTaskRequest request) {
    return tasks.start(request);
  }

  @GetMapping("/{id}")
  public JobTaskResponse get(@PathVariable String id) {
    return tasks.get(id);
  }

  @PostMapping("/{id}/complete-login")
  public JobTaskResponse completeLogin(@PathVariable String id) {
    return tasks.completeLogin(id);
  }

  @PostMapping("/{id}/cancel")
  public JobTaskResponse cancel(@PathVariable String id) {
    return tasks.cancel(id);
  }
}
