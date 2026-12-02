package com.jobbot.dashboard.repository;

import com.jobbot.dashboard.entity.LocalAccountEntity;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface AuthRepository extends JpaRepository<LocalAccountEntity, String> {
  List<LocalAccountEntity> findAllByAccountTokenIsNull();

  default boolean exists() {
    return count() > 0;
  }

  default boolean hasValidSession(String username, String token) {
    Optional<LocalAccountEntity> account = findById(username);
    return account.map(value -> token.equals(value.getAccountToken())).orElse(false);
  }
}
