package com.jobbot.dashboard.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public class PasswordChangeRequest {
  @NotBlank
  private String currentPassword;

  @NotBlank
  @Size(min = 10, max = 72)
  @Pattern(
      regexp = "^[A-Za-z0-9@#$%!&*]+$",
      message = "Password may contain only letters, numbers, or @#$%!&*.")
  private String newPassword;

  public String getCurrentPassword() {
    return currentPassword;
  }

  public void setCurrentPassword(String currentPassword) {
    this.currentPassword = currentPassword;
  }

  public String getNewPassword() {
    return newPassword;
  }

  public void setNewPassword(String newPassword) {
    this.newPassword = newPassword;
  }
}
