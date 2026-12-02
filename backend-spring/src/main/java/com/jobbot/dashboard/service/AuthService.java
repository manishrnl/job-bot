package com.jobbot.dashboard.service;

import com.jobbot.dashboard.dto.AuthCredentialsRequest;
import com.jobbot.dashboard.entity.LocalAccountEntity;
import com.jobbot.dashboard.mapper.AuthMapper;
import com.jobbot.dashboard.repository.AuthRepository;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AuthService {
  private static final Pattern PASSWORD_PATTERN = Pattern.compile("^[A-Za-z0-9@#$%!&*]+$");
  private final AuthRepository authRepository;
  private final AuthMapper authMapper;
  private final PasswordEncoder passwordEncoder;

  public AuthService(
      AuthRepository authRepository, AuthMapper authMapper, PasswordEncoder passwordEncoder) {
    this.authRepository = authRepository;
    this.authMapper = authMapper;
    this.passwordEncoder = passwordEncoder;
  }

  public boolean hasAccount() {
    return authRepository.exists();
  }

  @Transactional
  public LocalAccountEntity createFirstAccount(AuthCredentialsRequest credentials) {
    if (hasAccount()) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "The local account is already set up.");
    }
    validateNewPassword(credentials.getPassword());
    LocalAccountEntity account = authMapper.toEntity(
        credentials,
        passwordEncoder.encode(credentials.getPassword()),
        UUID.randomUUID().toString());
    authRepository.save(account);
    return account;
  }

  public LocalAccountEntity authenticate(String username, String password) {
    validatePassword(password);
    LocalAccountEntity account = authRepository.findById(authMapper.normalizeUsername(username))
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.UNAUTHORIZED, "Username or password is incorrect."));
    if (!passwordEncoder.matches(password, account.getPasswordHash())) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Username or password is incorrect.");
    }
    return account;
  }

  @Transactional
  public void changePassword(String username, String currentPassword, String newPassword) {
    authenticate(username, currentPassword);
    validateNewPassword(newPassword);
    LocalAccountEntity account = getAccount(username);
    account.setPasswordHash(passwordEncoder.encode(newPassword));
    authRepository.save(account);
  }

  @Transactional
  public void resetLocalAccount(String confirmation) {
    if (!"RESET".equals(confirmation)) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Type RESET to confirm account deletion.");
    }
    if (!hasAccount()) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "There is no local account to reset.");
    }
    authRepository.deleteAll();
  }

  public LocalAccountEntity getAccount(String username) {
    return authRepository.findById(username)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.UNAUTHORIZED, "The local account no longer exists."));
  }

  public boolean isValidSession(String username, String token) {
    return username != null && token != null && authRepository.hasValidSession(username, token);
  }

  @Transactional
  public void updateProfilePicture(String username, String imageDataUrl) {
    LocalAccountEntity account = getAccount(username);
    account.setProfilePicture(imageDataUrl);
    authRepository.save(account);
  }

  private void validatePassword(String password) {
    if (password == null || password.length() < 10 || password.length() > 72
        || password.getBytes(StandardCharsets.UTF_8).length > 72) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Password must be 10–72 characters (72 UTF-8 bytes maximum).");
    }
  }

  private void validateNewPassword(String password) {
    validatePassword(password);
    if (!PASSWORD_PATTERN.matcher(password).matches()) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Password may contain only letters, numbers, or @#$%!&*.");
    }
  }
}
