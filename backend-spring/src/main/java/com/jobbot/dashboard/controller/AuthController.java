package com.jobbot.dashboard.controller;

import com.jobbot.dashboard.dto.AuthCredentialsRequest;
import com.jobbot.dashboard.dto.AuthStateResponse;
import com.jobbot.dashboard.dto.PasswordChangeRequest;
import com.jobbot.dashboard.dto.ProfilePictureRequest;
import com.jobbot.dashboard.dto.ResetAccountRequest;
import com.jobbot.dashboard.entity.LocalAccountEntity;
import com.jobbot.dashboard.mapper.AuthMapper;
import com.jobbot.dashboard.service.AuthService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import java.util.Base64;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
  public static final String SESSION_USERNAME = "jobbot.username";
  public static final String SESSION_ACCOUNT_TOKEN = "jobbot.account-token";
  private final AuthService authService;
  private final AuthMapper authMapper;

  public AuthController(AuthService authService, AuthMapper authMapper) {
    this.authService = authService;
    this.authMapper = authMapper;
  }

  @GetMapping("/status")
  public AuthStateResponse status(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    Object username = session == null ? null : session.getAttribute(SESSION_USERNAME);
    Object token = session == null ? null : session.getAttribute(SESSION_ACCOUNT_TOKEN);
    LocalAccountEntity account = username instanceof String name
        && token instanceof String accountToken
        && authService.isValidSession(name, accountToken)
            ? authService.getAccount(name)
            : null;
    if (session != null && account == null) session.invalidate();
    if (account == null) {
      AuthStateResponse response = new AuthStateResponse();
      response.setSetupRequired(!authService.hasAccount());
      return response;
    }
    return authMapper.toResponse(account, false, true);
  }

  @PostMapping("/signup")
  public AuthStateResponse signup(
      @Valid @RequestBody AuthCredentialsRequest credentials, HttpServletRequest request) {
    LocalAccountEntity account = authService.createFirstAccount(credentials);
    setAuthenticatedSession(request.getSession(true), account);
    return authMapper.toResponse(account, false, true);
  }

  @PostMapping("/login")
  public AuthStateResponse login(
      @Valid @RequestBody AuthCredentialsRequest credentials, HttpServletRequest request) {
    LocalAccountEntity account =
        authService.authenticate(credentials.getUsername(), credentials.getPassword());
    setAuthenticatedSession(request.getSession(true), account);
    return authMapper.toResponse(account, false, true);
  }

  @PostMapping("/password")
  public Map<String, Boolean> changePassword(
      @Valid @RequestBody PasswordChangeRequest credentials, HttpServletRequest request) {
    authService.changePassword(
          currentUsername(request), credentials.getCurrentPassword(), credentials.getNewPassword());
    return Map.of("ok", true);
  }

  @PostMapping("/reset")
  public AuthStateResponse reset(
      @Valid @RequestBody ResetAccountRequest reset, HttpServletRequest request) {
    authService.resetLocalAccount(reset.getConfirmation());
    HttpSession session = request.getSession(false);
    if (session != null) session.invalidate();
    return new AuthStateResponse(true, false, null, null);
  }

  @PutMapping("/profile/picture")
  public AuthStateResponse updateProfilePicture(
      @Valid @RequestBody ProfilePictureRequest picture, HttpServletRequest request) {
    byte[] decoded;
    try {
      decoded = Base64.getDecoder().decode(
          picture.getImageDataUrl().substring(picture.getImageDataUrl().indexOf(',') + 1));
    } catch (IllegalArgumentException error) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Profile picture data is invalid.");
    }
    if (decoded.length > 1024 * 1024) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Profile pictures must be 1 MB or smaller.");
    }
    String username = currentUsername(request);
    authService.updateProfilePicture(username, picture.getImageDataUrl());
    return authMapper.toResponse(authService.getAccount(username), false, true);
  }

  @DeleteMapping("/profile/picture")
  public AuthStateResponse removeProfilePicture(HttpServletRequest request) {
    String username = currentUsername(request);
    authService.updateProfilePicture(username, null);
    return authMapper.toResponse(authService.getAccount(username), false, true);
  }

  @PostMapping("/logout")
  public Map<String, Boolean> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) session.invalidate();
    return Map.of("ok", true);
  }

  private void setAuthenticatedSession(HttpSession session, LocalAccountEntity account) {
    session.setAttribute(SESSION_USERNAME, account.getUsername());
    session.setAttribute(SESSION_ACCOUNT_TOKEN, account.getAccountToken());
  }

  private String currentUsername(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    Object username = session == null ? null : session.getAttribute(SESSION_USERNAME);
    Object token = session == null ? null : session.getAttribute(SESSION_ACCOUNT_TOKEN);
    if (!(username instanceof String accountName)
        || !(token instanceof String accountToken)
        || !authService.isValidSession(accountName, accountToken)) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Please sign in to continue.");
    }
    return accountName;
  }
}
