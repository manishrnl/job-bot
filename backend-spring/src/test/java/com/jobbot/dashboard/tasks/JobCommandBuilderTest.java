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
  void linkedinSearchUsesTheSelectedDryRunMode() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "Backend Engineer & whoami,Data Analyst", "", "Remote",
        1, "24h", true, false));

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
        JobAction.LINKEDIN_SEARCH, "", "", "", null, "", true, false));

    assertTrue(command.containsAll(List.of("apply", "linkedin", "--dry-run")));
    assertFalse(command.contains("--keywords"));
    assertFalse(command.contains("--location"));
    assertFalse(command.contains("--limit"));
    assertFalse(command.contains("--posted"));
  }

  @Test
  void linkedinSearchAcceptsJobLimitsAbovePreviousMaximum() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "", "", "", 1000, "", true, false));

    assertTrue(command.containsAll(List.of("--limit", "1000")));
  }

  @Test
  void csvBatchRunsTheDedicatedBatchCommand() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.PREPARE_CSV_BATCH, "", "", "", null, "", true, false));

    assertTrue(command.contains("batch-csv"));
    assertTrue(command.contains("--csv"));
    assertTrue(command.stream().anyMatch(argument ->
        argument.replace("\\", "/").endsWith("data/Jobs.csv")));
  }

  @Test
  void buildResumeRequiresJobUrl() {
    assertThrows(ResponseStatusException.class, () -> builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "", "", "", null, "", true, false)));
  }

  @Test
  void buildResumePassesJobUrlAndRoleAsSeparateArguments() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "Software Engineer", "https://wellfound.com/jobs/123",
        "", null, "", true, false));

    assertTrue(command.containsAll(List.of("prepare", "--url",
        "https://wellfound.com/jobs/123")));
  }

  @Test
  void commandPreviewOmitsPythonScriptAndQuotesJobUrl() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "", "https://wellfound.com/jobs/123", "", null, "", true, false));

    assertEquals("jb prepare --url \"https://wellfound.com/jobs/123\"", builder.display(command));
  }

  @Test
  void buildResumePassesManualJobDetailsToPrepare() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "", "https://naukri.com/job/123", "",
        null, "", true, false,
        "Associate Software Engineer", "Example Co", "Build Java APIs and React applications."));

    assertTrue(command.containsAll(List.of("prepare", "--url", "https://naukri.com/job/123")));
    assertTrue(command.containsAll(List.of("--title", "Associate Software Engineer",
        "--company", "Example Co", "--jd-text", "Build Java APIs and React applications.")));
  }

  @Test
  void buildResumePassesCompleteJobDataAndExtractsTitleAndCompany() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "", "https://naukri.com/job/123", "",
        null, "", true, false,
        "", "",
        "Job title: Senior Java Engineer\nCompany: Example Co\nLocation: Remote\nBuild REST APIs."));

    assertTrue(command.containsAll(List.of("--title", "Senior Java Engineer",
        "--company", "Example Co")));
  }

  @Test
  void buildResumeUrlAndJdPassesBothInputs() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME_URL_JD, "", "https://naukri.com/job/123", "",
        null, "", true, false,
        "", "", "Job title: Java Engineer\nCompany: Example Co\nBuild REST APIs."));

    assertTrue(command.containsAll(List.of("prepare", "--url", "https://naukri.com/job/123",
        "--title", "Java Engineer", "--company", "Example Co")));
    assertTrue(command.contains("--jd-text"));
  }

  @Test
  void buildResumeJdOnlyDoesNotRequireUrl() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME_JD, "", "", "",
        null, "", true, false,
        "", "", "Job title: Backend Engineer\nCompany: Example Co\nBuild APIs."));

    assertTrue(command.contains("prepare"));
    assertFalse(command.contains("--url"));
    assertTrue(command.contains("--jd-text"));
  }

  @Test
  void buildResumeRejectsNonHttpJobUrls() {
    assertThrows(ResponseStatusException.class, () -> builder.build(new JobTaskRequest(
        JobAction.BUILD_RESUME, "", "file:///etc/passwd", "", null, "", true, false)));
  }

  @Test
  void liveLinkedinSearchRequiresExplicitConfirmation() {
    assertThrows(ResponseStatusException.class, () -> builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "Backend Engineer", "", "Remote",
        1, null, false, false)));
  }

  @Test
  void confirmedLiveLinkedinSearchUsesExplicitLiveMode() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_SEARCH, "Backend Engineer", "", "Remote",
        1, null, false, true));

    assertTrue(command.contains("--live"));
    assertFalse(command.contains("--dry-run"));
  }

  @Test
  void liveLinkedinApplyStillRequiresExplicitConfirmation() {
    assertThrows(ResponseStatusException.class, () -> builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_APPLY, "Backend Engineer", "", "Remote",
        1, null, false, false)));
  }

  @Test
  void confirmedLinkedinApplyUsesExplicitLiveMode() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.LINKEDIN_APPLY, "Backend Engineer", "", "Remote",
        1, null, false, true));

    assertTrue(command.contains("--live"));
    assertFalse(command.contains("--dry-run"));
  }

  @Test
  void googleDocumentPreparationCanNeverSubmitApplications() {
    List<String> command = builder.build(new JobTaskRequest(
        JobAction.GOOGLE_JOBS, "Backend Engineer", "", "Remote",
        1, "1w", false, false));

    assertTrue(command.contains("google"));
    assertFalse(command.contains("--dry-run"));
  }

  @Test
  void googleSearchRejectsAJobUrlAsKeywords() {
    ResponseStatusException error = assertThrows(ResponseStatusException.class, () -> builder.build(
        new JobTaskRequest(JobAction.GOOGLE_JOBS, "https://wellfound.com/jobs/123", "",
            "Remote", 1, "", true, false)));

    assertTrue(error.getReason().contains("job URL is not a Google Jobs search keyword"));
  }
}
