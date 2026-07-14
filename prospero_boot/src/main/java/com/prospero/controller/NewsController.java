package com.prospero.controller;

import com.prospero.dto.MacroNewsDto;
import com.prospero.service.MacroNewsService;
import com.prospero.service.CryptoNewsService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/news")
@RequiredArgsConstructor
@Slf4j
public class NewsController {

    private final MacroNewsService macroNewsService;
    private final CryptoNewsService cryptoNewsService;

    @GetMapping("/macro")
    public ResponseEntity<Map<String, Object>> getMacroNews(
            @RequestParam(required = false) String date) {
        log.info("경제지표 뉴스 조회 - 날짜: {}", date != null ? date : "오늘");
        try {
            List<MacroNewsDto> newsList = macroNewsService.getMacroNews(date != null ? date : "");

            if (newsList == null || newsList.isEmpty()) {
                // 데이터 없음: iOS/Lambda 계약과 통일 — news는 항상 빈 배열, count=0
                return ResponseEntity.ok(Map.of(
                        "news", List.of(),
                        "count", 0
                ));
            }

            return ResponseEntity.ok(Map.of(
                    "news", newsList,
                    "count", newsList.size()
            ));
        } catch (Exception e) {
            log.error("경제지표 뉴스 조회 중 오류 발생", e);
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        }
    }

    @GetMapping("/crypto")
    public ResponseEntity<Map<String, Object>> getCryptoNews(
            @RequestParam(required = false) String date) {
        log.info("크립토 뉴스 조회 - 날짜: {}", date != null ? date : "오늘");
        try {
            List<MacroNewsDto> newsList = cryptoNewsService.getCryptoNews(date != null ? date : "");

            if (newsList == null || newsList.isEmpty()) {
                // 데이터 없음: iOS/Lambda 계약과 통일 — news는 항상 빈 배열, count=0
                return ResponseEntity.ok(Map.of(
                        "news", List.of(),
                        "count", 0
                ));
            }

            return ResponseEntity.ok(Map.of(
                    "news", newsList,
                    "count", newsList.size()
            ));
        } catch (Exception e) {
            log.error("크립토 뉴스 조회 중 오류 발생", e);
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        }
    }
}
