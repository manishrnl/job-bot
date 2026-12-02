package com.jobbot.dashboard.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public class ProfilePictureRequest {
  @NotBlank
  @Size(max = 1_398_200)
  @Pattern(
      regexp = "^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/]+={0,2}$",
      message = "Choose a PNG, JPEG, or WebP profile picture.")
  private String imageDataUrl;

  public String getImageDataUrl() {
    return imageDataUrl;
  }

  public void setImageDataUrl(String imageDataUrl) {
    this.imageDataUrl = imageDataUrl;
  }
}
