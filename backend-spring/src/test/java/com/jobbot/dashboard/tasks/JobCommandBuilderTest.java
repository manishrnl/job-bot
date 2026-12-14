package com.jobbot.dashboard.tasks;

import com.jobbot.dashboard.dto.JobTaskRequest;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;

class JobCommandBuilderTest {
  private final JobCommandBuilder builder = new JobCommandBuilder("../");

  @Test
  void linkedinSearchBuildsOnlyTheDryRunArgumentList() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "Backend Engineer & whoami,Data Analyst", "Remote",
        1, "24h", false, false, false));

    assertEquals("apply", command.get(2));
    assertEquals("linkedin", command.get(3));
    assertEquals(List.of("Backend Engineer & whoami", "Data Analyst"),
        command.subList(command.indexOf("--keywords") + 1, command.indexOf("--location")));
    assertFalse(command.contains("whoami"));
    assertTrue(command.contains("--dry-run"));
    assertFalse(command.contains("&&"));
  }

  @Test
  void linkedinSearchWithoutOverridesUsesSavedSettings() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "", "", null, "", true, false, false));

    assertTrue(command.containsAll(List.of("apply", "linkedin", "--dry-run")));
    assertFalse(command.contains("--keywords"));
    assertFalse(command.contains("--location"));
    assertFalse(command.contains("--limit"));
    assertFalse(command.contains("--posted"));
  }

  @Test
  void linkedinSearchAcceptsJobLimitsAbovePreviousMaximum() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "", "", 1000, "", true, false, false));

    assertTrue(command.containsAll(List.of("--limit", "1000")));
  }

  @Test
  void buildResumeWithoutRoleUsesSavedSettings() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "", "", null, "", true, false, false));

    assertTrue(command.contains("build"));
    assertFalse(command.contains("--role"));
  }

  @Test
  void liveLinkedinApplyRequiresExplicitConfirmation() {
    assertThrows(ResponseStatusException.class, () -> builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_APPLY, "Backend Engineer", "Remote",
        1, null, false, false, false)));
  }

  @Test
  void googleDocumentPreparationCanNeverSubmitApplications() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.GOOGLE_JOBS, "Backend Engineer", "Remote",
        1, "1w", false, false, true));

    assertTrue(command.contains("google"));
    assertFalse(command.contains("--dry-run"));
  }
}
