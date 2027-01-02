package com.jobbot.dashboard.advices;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.server.ResponseStatusException;

@RestControllerAdvice
public class GlobalExceptionHandler {
  @ExceptionHandler(ResponseStatusException.class)
  public ResponseEntity<ApiError> handleStatus(ResponseStatusException error) {
    return ResponseEntity.status(error.getStatusCode())
        .body(new ApiError(error.getReason() == null ? "Request failed." : error.getReason()));
  }

  @ExceptionHandler(MethodArgumentNotValidException.class)
  public ResponseEntity<ApiError> handleValidation(MethodArgumentNotValidException error) {
    String message = error.getBindingResult().getFieldErrors().stream()
        .findFirst().map(FieldError::getDefaultMessage).orElse("Invalid request.");
    return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(new ApiError(message));
  }

  @ExceptionHandler(HttpMessageNotReadableException.class)
  public ResponseEntity<ApiError> handleUnreadable(HttpMessageNotReadableException error) {
    return ResponseEntity.status(HttpStatus.BAD_REQUEST)
        .body(new ApiError("The request was invalid. Choose a valid workflow and refresh the page."));
  }
}
