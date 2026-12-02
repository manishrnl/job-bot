package com.jobbot.dashboard.service;

import com.jobbot.dashboard.entity.LocalAccountEntity;
import com.jobbot.dashboard.repository.AuthRepository;
import java.util.UUID;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class AccountTokenMigration implements ApplicationRunner {
  private final AuthRepository authRepository;

  public AccountTokenMigration(AuthRepository authRepository) {
    this.authRepository = authRepository;
  }

  @Override
  @Transactional
  public void run(ApplicationArguments args) {
    for (LocalAccountEntity account : authRepository.findAllByAccountTokenIsNull()) {
      account.setAccountToken(UUID.randomUUID().toString());
      authRepository.save(account);
    }
  }
}
