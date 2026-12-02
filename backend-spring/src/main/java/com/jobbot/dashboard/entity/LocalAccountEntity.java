package com.jobbot.dashboard.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "local_account")
public class LocalAccountEntity {
  @Id
  @Column(nullable = false, length = 254)
  private String username;

  @Column(name = "password_hash", nullable = false, length = 100)
  private String passwordHash;

  @Column(name = "account_token", nullable = false, length = 36)
  private String accountToken;

  @Column(name = "profile_picture", columnDefinition = "TEXT")
  private String profilePicture;

  public LocalAccountEntity() {}

  public LocalAccountEntity(
      String username, String passwordHash, String accountToken, String profilePicture) {
    this.username = username;
    this.passwordHash = passwordHash;
    this.accountToken = accountToken;
    this.profilePicture = profilePicture;
  }

  public String getUsername() {
    return username;
  }

  public void setUsername(String username) {
    this.username = username;
  }

  public String getPasswordHash() {
    return passwordHash;
  }

  public void setPasswordHash(String passwordHash) {
    this.passwordHash = passwordHash;
  }

  public String getAccountToken() {
    return accountToken;
  }

  public void setAccountToken(String accountToken) {
    this.accountToken = accountToken;
  }

  public String getProfilePicture() {
    return profilePicture;
  }

  public void setProfilePicture(String profilePicture) {
    this.profilePicture = profilePicture;
  }
}
