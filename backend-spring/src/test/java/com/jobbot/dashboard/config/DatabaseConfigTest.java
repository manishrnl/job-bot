package com.jobbot.dashboard.config;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.io.InputStream;
import java.util.Map;
import java.util.Properties;
import org.junit.jupiter.api.Test;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.core.env.PropertySourcesPropertyResolver;

class DatabaseConfigTest {
  @Test
  void resolvesDashedDotenvKeys() throws IOException {
    Properties application = loadApplicationProperties();
    PropertySourcesPropertyResolver resolver = resolver(Map.of(
        "DATABASE-URL", "postgresql://test-user:test-password@db.example/neondb",
        "DATABASE-USERNAME", "test-user",
        "DATABASE-PASSWORD", "test-password"));

    assertEquals(
        "postgresql://test-user:test-password@db.example/neondb",
        resolver.resolveRequiredPlaceholders(application.getProperty("spring.datasource.url")));
    assertEquals(
        "test-user",
        resolver.resolveRequiredPlaceholders(application.getProperty("spring.datasource.username")));
    assertEquals(
        "test-password",
        resolver.resolveRequiredPlaceholders(application.getProperty("spring.datasource.password")));
  }

  @Test
  void resolvesUnderscoreEnvironmentKeys() throws IOException {
    Properties application = loadApplicationProperties();
    PropertySourcesPropertyResolver resolver = resolver(Map.of(
        "DATABASE_URL", "postgresql://db.example/neondb",
        "DATABASE_USERNAME", "test-user",
        "DATABASE_PASSWORD", "test-password"));

    assertEquals(
        "postgresql://db.example/neondb",
        resolver.resolveRequiredPlaceholders(application.getProperty("spring.datasource.url")));
    assertEquals(
        "test-user",
        resolver.resolveRequiredPlaceholders(application.getProperty("spring.datasource.username")));
    assertEquals(
        "test-password",
        resolver.resolveRequiredPlaceholders(application.getProperty("spring.datasource.password")));
  }

  @Test
  void stripsUriCredentialsAndNormalizesPostgresJdbcOptions() {
    assertEquals(
        "jdbc:postgresql://db.example/neondb?sslmode=require&channelBinding=require",
        DatabaseConfig.normalizeJdbcUrl(
            "postgresql://test-user:test-password@db.example/neondb?sslmode=require&channel_binding=require"));
  }

  @Test
  void preservesH2UrlsAndExistingJdbcUrls() {
    assertEquals(
        "jdbc:h2:mem:test",
        DatabaseConfig.normalizeJdbcUrl("jdbc:h2:mem:test"));
    assertEquals(
        "jdbc:postgresql://db.example/neondb",
        DatabaseConfig.normalizeJdbcUrl("jdbc:postgresql://db.example/neondb"));
  }

  private Properties loadApplicationProperties() throws IOException {
    Properties properties = new Properties();
    try (InputStream input = getClass().getClassLoader().getResourceAsStream("application.properties")) {
      if (input == null) throw new IOException("application.properties was not found.");
      properties.load(input);
    }
    return properties;
  }

  private PropertySourcesPropertyResolver resolver(Map<String, Object> values) {
    MutablePropertySources sources = new MutablePropertySources();
    sources.addFirst(new MapPropertySource("test-environment", values));
    return new PropertySourcesPropertyResolver(sources);
  }
}
