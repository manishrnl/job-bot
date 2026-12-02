package com.jobbot.dashboard.security;

import com.jobbot.dashboard.controller.AuthController;
import com.jobbot.dashboard.service.AuthService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.net.URI;
import java.util.Set;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

@Component
public class LocalApiInterceptor implements HandlerInterceptor {
  private static final Set<String> PUBLIC_PATHS = Set.of(
      "/api/auth/status",
      "/api/auth/signup",
      "/api/auth/login",
      "/api/auth/logout",
      "/api/auth/reset",
      "/api/health");
  private final AuthService authService;

  public LocalApiInterceptor(AuthService authService) {
    this.authService = authService;
  }

  @Override
  public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler)
      throws Exception {
    if (!isLoopback(request.getHeader("Host"))) {
      response.sendError(HttpServletResponse.SC_FORBIDDEN, "Local access only.");
      return false;
    }
    if (isWrite(request.getMethod()) && !isAllowedOrigin(request.getHeader("Origin"))) {
      response.sendError(HttpServletResponse.SC_FORBIDDEN, "Request origin is not allowed.");
      return false;
    }
    if (PUBLIC_PATHS.contains(request.getRequestURI())) return true;
    HttpSession session = request.getSession(false);
    if (session != null) {
      Object username = session.getAttribute(AuthController.SESSION_USERNAME);
      Object token = session.getAttribute(AuthController.SESSION_ACCOUNT_TOKEN);
      if (username instanceof String accountName
          && token instanceof String accountToken
          && authService.isValidSession(accountName, accountToken)) {
        return true;
      }
      session.invalidate();
    }
    response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
    response.setContentType("application/json");
    response.setCharacterEncoding("UTF-8");
    response.getWriter().write("{\"error\":\"Please sign in to continue.\"}");
    return false;
  }

  private boolean isAllowedOrigin(String origin) {
    if (origin == null || origin.isBlank()) return false;
    try {
      URI uri = URI.create(origin);
      return "http".equals(uri.getScheme())
          && (uri.getPort() == 8080 || uri.getPort() == 5173)
          && isLoopback(uri.getHost());
    } catch (IllegalArgumentException error) {
      return false;
    }
  }

  private boolean isLoopback(String hostHeader) {
    if (hostHeader == null || hostHeader.isBlank()) return false;
    String host = hostHeader.toLowerCase();
    int colon = host.lastIndexOf(':');
    if (colon >= 0 && host.indexOf(':') == colon) host = host.substring(0, colon);
    return host.equals("127.0.0.1") || host.equals("localhost");
  }

  private boolean isWrite(String method) {
    return Set.of("POST", "PUT", "PATCH", "DELETE").contains(method);
  }
}
