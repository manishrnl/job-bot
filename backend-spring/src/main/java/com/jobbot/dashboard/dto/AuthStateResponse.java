package com.jobbot.dashboard.dto;

public class AuthStateResponse {
  private boolean setupRequired;
  private boolean authenticated;
  private String username;
  private String profilePicture;

  public AuthStateResponse() {}

  public AuthStateResponse(
      boolean setupRequired, boolean authenticated, String username, String profilePicture) {
    this.setupRequired = setupRequired;
    this.authenticated = authenticated;
    this.username = username;
    this.profilePicture = profilePicture;
  }

  public boolean isSetupRequired() {
    return setupRequired;
  }

  public void setSetupRequired(boolean setupRequired) {
    this.setupRequired = setupRequired;
  }

  public boolean isAuthenticated() {
    return authenticated;
  }

  public void setAuthenticated(boolean authenticated) {
    this.authenticated = authenticated;
  }

  public String getUsername() {
    return username;
  }

  public void setUsername(String username) {
    this.username = username;
  }

  public String getProfilePicture() {
    return profilePicture;
  }

  public void setProfilePicture(String profilePicture) {
    this.profilePicture = profilePicture;
  }
}
