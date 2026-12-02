package com.jobbot.dashboard.config;

import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DatabaseConfig {
  @Bean
  DataSource dataSource(
      @Value("${spring.datasource.url}") String url,
      @Value("${spring.datasource.username}") String username,
      @Value("${spring.datasource.password}") String password) {
    return DataSourceBuilder.create()
        .url(normalizeJdbcUrl(url))
        .username(username)
        .password(password)
        .build();
  }

  static String normalizeJdbcUrl(String value) {
    String url = value.trim();
    if (url.startsWith("jdbc:")) {
      url = url.substring("jdbc:".length());
    }

    if (!url.startsWith("postgresql://") && !url.startsWith("postgres://")) {
      return value.trim();
    }

    int authorityStart = url.indexOf("://") + 3;
    int authorityEnd = firstIndexOf(url, authorityStart, '/', '?', '#');
    int userInfoEnd = url.lastIndexOf('@', authorityEnd - 1);
    if (userInfoEnd >= authorityStart) {
      url = url.substring(0, authorityStart) + url.substring(userInfoEnd + 1);
    }

    if (url.startsWith("postgres://")) {
      url = "postgresql://" + url.substring("postgres://".length());
    }
    url = url.replaceAll("(?i)([?&])channel_binding=", "$1channelBinding=");
    return "jdbc:" + url;
  }

  private static int firstIndexOf(String value, int start, char... delimiters) {
    int end = value.length();
    for (char delimiter : delimiters) {
      int index = value.indexOf(delimiter, start);
      if (index >= 0 && index < end) {
        end = index;
      }
    }
    return end;
  }
}
