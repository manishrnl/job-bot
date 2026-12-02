package com.jobbot.dashboard.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public class AuthCredentialsRequest {
  @NotBlank
  @Size(min = 3, max = 254)
  @Pattern(
      regexp = "^(?:[A-Za-z0-9._-]{3,32}|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,})$",
      message = "Use a 3–32 character username or a valid email address.")
  private String username;

  @NotBlank
  @Size(min = 10, max = 72)
  private String password;

  public AuthCredentialsRequest() {}

  public String getUsername() {
    return username;
  }

  public void setUsername(String username) {
    this.username = username;
  }

  public String getPassword() {
    return password;
  }

  public void setPassword(String password) {
    this.password = password;
  }
}
