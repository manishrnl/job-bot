package com.jobbot.dashboard;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.security.servlet.UserDetailsServiceAutoConfiguration;

@SpringBootApplication(exclude = UserDetailsServiceAutoConfiguration.class)
public class JobBotDashboardApplication {
  public static void main(String[] args) {
    SpringApplication.run(JobBotDashboardApplication.class, args);
  }
}
