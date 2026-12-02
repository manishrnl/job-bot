package com.jobbot.dashboard.config;

import com.jobbot.dashboard.security.LocalApiInterceptor;
import java.nio.file.Path;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebConfig implements WebMvcConfigurer {
  private final LocalApiInterceptor localApiInterceptor;
  private final Path frontendDist;

  public WebConfig(
      LocalApiInterceptor localApiInterceptor,
      @Value("${jobbot.root:.}") String root) {
    this.localApiInterceptor = localApiInterceptor;
    this.frontendDist = Path.of(root).toAbsolutePath().normalize()
        .resolve("frontend-react-web-pages").resolve("dist");
  }

  @Override
  public void addInterceptors(InterceptorRegistry registry) {
    registry.addInterceptor(localApiInterceptor).addPathPatterns("/api/**");
  }

  @Override
  public void addResourceHandlers(ResourceHandlerRegistry registry) {
    registry.addResourceHandler("/assets/**")
        .addResourceLocations(frontendDist.resolve("assets").toUri().toString());
  }
}
