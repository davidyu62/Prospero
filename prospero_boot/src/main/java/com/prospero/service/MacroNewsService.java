package com.prospero.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.prospero.dto.MacroNewsDto;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.UriComponentsBuilder;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

@Service
@Slf4j
public class MacroNewsService {

    private static final String NEWSAPI_URL = "https://newsapi.org/v2/everything";

    @Value("${newsapi.api.key:}")
    private String newsapiApiKey;

    private final RestTemplate restTemplate = new RestTemplate();
    private final ObjectMapper objectMapper = new ObjectMapper();

    public List<MacroNewsDto> getMacroNews(String date) {
        if (newsapiApiKey == null || newsapiApiKey.isEmpty()) {
            log.error("NewsAPI 키가 설정되지 않았습니다.");
            return null;
        }

        try {
            LocalDate targetDate = parseDate(date);
            DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyy-MM-dd");

            LocalDate fromDate;
            LocalDate toDate;

            // date 파라미터가 있으면 해당 날짜만, 없으면 최근 3일
            if (date == null || date.isEmpty()) {
                fromDate = LocalDate.now().minusDays(3);
                toDate = LocalDate.now().plusDays(1);
                log.debug("날짜 지정 없음. 최근 3일간의 뉴스 조회 ({}  ~ {})", fromDate, toDate);
            } else {
                fromDate = targetDate;
                toDate = targetDate.plusDays(1);
                log.debug("날짜 지정 됨. {} 뉴스 조회", targetDate);
            }

            String fromStr = fromDate.format(formatter);
            String toStr = toDate.format(formatter);

            String query = "\"Federal Reserve\" OR \"rate decision\" OR \"inflation data\" OR \"CPI report\" OR \"jobs report\" OR FOMC OR \"treasury yield\" OR \"monetary policy\"";
            String domains = "reuters.com,bloomberg.com,wsj.com,cnbc.com,marketwatch.com,ft.com,apnews.com,businessinsider.com";

            String url = UriComponentsBuilder.fromHttpUrl(NEWSAPI_URL)
                    .queryParam("q", query)
                    .queryParam("domains", domains)
                    .queryParam("language", "en")
                    .queryParam("sortBy", "publishedAt")
                    .queryParam("from", fromStr)
                    .queryParam("to", toStr)
                    .queryParam("pageSize", "10")
                    .queryParam("apiKey", newsapiApiKey)
                    .build()
                    .toUriString();

            log.debug("NewsAPI 신뢰 소스 경제 이벤트 뉴스 조회: {}", url);

            String response = restTemplate.getForObject(url, String.class);
            JsonNode jsonResponse = objectMapper.readTree(response);

            if (!jsonResponse.has("status") || !"ok".equals(jsonResponse.get("status").asText())) {
                String errorMsg = jsonResponse.has("message") ?
                        jsonResponse.get("message").asText() : "API 요청 실패";
                log.error("NewsAPI 에러: {}", errorMsg);
                return null;
            }

            JsonNode articles = jsonResponse.get("articles");
            List<MacroNewsDto> newsList = new ArrayList<>();

            if (articles != null && articles.isArray()) {
                for (JsonNode item : articles) {
                    try {
                        String title = item.get("title").asText();
                        String description = item.get("description").asText("");
                        String url_str = item.get("url").asText();
                        String sourceName = item.get("source").get("name").asText("");
                        String publishedAt = item.get("publishedAt").asText();

                        MacroNewsDto newsDto = MacroNewsDto.builder()
                                .title(title)
                                .description(description)
                                .url(url_str)
                                .source(sourceName)
                                .publishedAt(publishedAt)
                                .sentimentScore(null)
                                .build();

                        newsList.add(newsDto);
                    } catch (Exception e) {
                        log.warn("뉴스 항목 파싱 실패: {}", e.getMessage());
                    }
                }
            }

            if (newsList.isEmpty()) {
                log.warn("NewsAPI에서 경제뉴스를 찾을 수 없음");
                return null;
            }

            log.info("NewsAPI에서 {} 개의 신뢰 소스 경제 뉴스 조회 성공", newsList.size());
            return newsList;

        } catch (HttpClientErrorException e) {
            log.error("NewsAPI HTTP 에러 ({}): {}", e.getStatusCode(), e.getMessage());
            return null;
        } catch (Exception e) {
            log.error("NewsAPI 조회 중 오류 발생: {}", e.getMessage(), e);
            return null;
        }
    }

    private LocalDate parseDate(String dateStr) {
        if (dateStr == null || dateStr.isEmpty()) {
            return LocalDate.now();
        }
        try {
            DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyyMMdd");
            return LocalDate.parse(dateStr, formatter);
        } catch (Exception e) {
            log.warn("날짜 파싱 실패: {}, 오늘 날짜로 설정", dateStr);
            return LocalDate.now();
        }
    }
}
