package com.jobbot.dashboard.dto;

import jakarta.validation.constraints.NotBlank;

public class ResetAccountRequest {
  @NotBlank
  private String confirmation;

  public String getConfirmation() {
    return confirmation;
  }

  public void setConfirmation(String confirmation) {
    this.confirmation = confirmation;
  }
}
