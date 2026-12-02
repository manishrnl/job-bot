package com.jobbot.dashboard.auth;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "jobbot.python-api-enabled=false",
        "spring.datasource.url=jdbc:h2:mem:jobbot-auth-test;DB_CLOSE_DELAY=-1"
    })
class AuthFlowTest {
  @LocalServerPort
  private int port;

  @Autowired
  private TestRestTemplate rest;

  @Test
  void createsOneLocalAccountAndAuthenticatesIt() {
    ResponseEntity<JsonNode> beforeSetup = rest.getForEntity(url("/api/auth/status"), JsonNode.class);
    assertTrue(beforeSetup.getBody().path("setupRequired").asBoolean());
    ResponseEntity<JsonNode> unauthenticatedTasks = rest.getForEntity(url("/api/tasks"), JsonNode.class);
    assertEquals(HttpStatus.UNAUTHORIZED, unauthenticatedTasks.getStatusCode());

    HttpHeaders untrustedHeaders = new HttpHeaders();
    untrustedHeaders.setContentType(MediaType.APPLICATION_JSON);
    untrustedHeaders.setOrigin("http://attacker.example:5173");
    ResponseEntity<JsonNode> blockedSignup = rest.exchange(
        url("/api/auth/signup"),
        HttpMethod.POST,
        new HttpEntity<>(Map.of("username", "ManishRajnl@zohomail.in", "password", "correcthorse42"), untrustedHeaders),
        JsonNode.class);
    assertEquals(HttpStatus.FORBIDDEN, blockedSignup.getStatusCode());

    ResponseEntity<JsonNode> signup = post("/api/auth/signup", Map.of(
        "username", "ManishRajnl@zohomail.in", "password", "correcthorse42"));
    assertEquals(HttpStatus.OK, signup.getStatusCode());
    assertTrue(signup.getBody().path("authenticated").asBoolean());
    assertEquals("manishrajnl@zohomail.in", signup.getBody().path("username").asText());

    ResponseEntity<JsonNode> afterSetup = rest.getForEntity(url("/api/auth/status"), JsonNode.class);
    assertFalse(afterSetup.getBody().path("setupRequired").asBoolean());

    ResponseEntity<JsonNode> badLogin = post("/api/auth/login", Map.of(
        "username", "manishrajnl@zohomail.in", "password", "incorrect-password"));
    assertEquals(HttpStatus.UNAUTHORIZED, badLogin.getStatusCode());

    ResponseEntity<JsonNode> login = post("/api/auth/login", Map.of(
        "username", "manishrajnl@zohomail.in", "password", "correcthorse42"));
    assertEquals(HttpStatus.OK, login.getStatusCode());
    assertTrue(login.getBody().path("authenticated").asBoolean());
    String sessionCookie = login.getHeaders().getFirst(HttpHeaders.SET_COOKIE).split(";", 2)[0];

    ResponseEntity<JsonNode> picture = rest.exchange(
        url("/api/auth/profile/picture"),
        HttpMethod.PUT,
        new HttpEntity<>(Map.of("imageDataUrl", "data:image/png;base64,aGVsbG8="), headers(sessionCookie)),
        JsonNode.class);
    assertEquals(HttpStatus.OK, picture.getStatusCode());
    assertEquals("data:image/png;base64,aGVsbG8=", picture.getBody().path("profilePicture").asText());

    ResponseEntity<JsonNode> changedPassword = rest.exchange(
        url("/api/auth/password"),
        HttpMethod.POST,
        new HttpEntity<>(Map.of("currentPassword", "correcthorse42", "newPassword", "betterpassword43"),
            headers(sessionCookie)),
        JsonNode.class);
    assertEquals(HttpStatus.OK, changedPassword.getStatusCode());
    assertEquals(HttpStatus.UNAUTHORIZED, post("/api/auth/login", Map.of(
        "username", "manishrajnl@zohomail.in", "password", "correcthorse42")).getStatusCode());
    assertEquals(HttpStatus.OK, post("/api/auth/login", Map.of(
        "username", "manishrajnl@zohomail.in", "password", "betterpassword43")).getStatusCode());

    ResponseEntity<JsonNode> duplicateSignup = post("/api/auth/signup", Map.of(
        "username", "another-user", "password", "correcthorse43"));
    assertEquals(HttpStatus.CONFLICT, duplicateSignup.getStatusCode());

    ResponseEntity<JsonNode> invalidReset = post("/api/auth/reset", Map.of("confirmation", "reset"));
    assertEquals(HttpStatus.BAD_REQUEST, invalidReset.getStatusCode());
    ResponseEntity<JsonNode> reset = post("/api/auth/reset", Map.of("confirmation", "RESET"));
    assertEquals(HttpStatus.OK, reset.getStatusCode());
    assertTrue(reset.getBody().path("setupRequired").asBoolean());
    assertTrue(reset.getBody().path("username").isNull());
    assertTrue(rest.getForEntity(url("/api/auth/status"), JsonNode.class).getBody().path("setupRequired").asBoolean());

    ResponseEntity<JsonNode> recreated = post("/api/auth/signup", Map.of(
        "username", "ManishRajnl@zohomail.in", "password", "newaccountpassword"));
    assertEquals(HttpStatus.OK, recreated.getStatusCode());
    HttpHeaders staleHeaders = headers(sessionCookie);
    ResponseEntity<JsonNode> staleSession = rest.exchange(
        url("/api/auth/status"), HttpMethod.GET, new HttpEntity<>(staleHeaders), JsonNode.class);
    assertFalse(staleSession.getBody().path("authenticated").asBoolean());
    ResponseEntity<JsonNode> staleTasks = rest.exchange(
        url("/api/tasks"), HttpMethod.GET, new HttpEntity<>(staleHeaders), JsonNode.class);
    assertEquals(HttpStatus.UNAUTHORIZED, staleTasks.getStatusCode());
  }

  private ResponseEntity<JsonNode> post(String path, Object body) {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.setOrigin("http://localhost:8080");
    return rest.exchange(url(path), HttpMethod.POST, new HttpEntity<>(body, headers), JsonNode.class);
  }

  private String url(String path) {
    return "http://localhost:" + port + path;
  }

  private HttpHeaders headers() {
    return headers(null);
  }

  private HttpHeaders headers(String sessionCookie) {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.setOrigin("http://localhost:8080");
    if (sessionCookie != null) headers.set(HttpHeaders.COOKIE, sessionCookie);
    return headers;
  }
}
