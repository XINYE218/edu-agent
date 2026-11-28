package com.example.eduagentbackend.controller;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
@RequestMapping("/api/ai")
public class AiProxyController {

    private final RestClient restClient;

    // 构造器注入
    public AiProxyController(RestClient.Builder builder,
                             @Value("${ai.base-url:http://127.0.0.1:8000}") String baseUrl) {
        this.restClient = builder.baseUrl(baseUrl).build();
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return restClient.get() // 发送GET请求
                .uri("/ai/health") // 请求路径
                .retrieve()// 发送请求并获取响应
                .body(new ParameterizedTypeReference<Map<String, Object>>() {
                });// 把返回的 JSON 解析成 Map
    }
}
