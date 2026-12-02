package com.jobbot.dashboard.mapper;

import com.jobbot.dashboard.dto.AuthCredentialsRequest;
import com.jobbot.dashboard.dto.AuthStateResponse;
import com.jobbot.dashboard.entity.LocalAccountEntity;
import java.util.Locale;
import org.modelmapper.ModelMapper;
import org.springframework.stereotype.Component;

@Component
public class AuthMapper {
  private final ModelMapper modelMapper;

  public AuthMapper(ModelMapper modelMapper) {
    this.modelMapper = modelMapper;
  }

  public LocalAccountEntity toEntity(
      AuthCredentialsRequest request, String passwordHash, String accountToken) {
    LocalAccountEntity entity = modelMapper.map(request, LocalAccountEntity.class);
    entity.setUsername(normalizeUsername(request.getUsername()));
    entity.setPasswordHash(passwordHash);
    entity.setAccountToken(accountToken);
    return entity;
  }

  public AuthStateResponse toResponse(
      LocalAccountEntity account, boolean setupRequired, boolean authenticated) {
    AuthStateResponse response = modelMapper.map(account, AuthStateResponse.class);
    response.setSetupRequired(setupRequired);
    response.setAuthenticated(authenticated);
    return response;
  }

  public String normalizeUsername(String username) {
    return username.trim().toLowerCase(Locale.ROOT);
  }
}
