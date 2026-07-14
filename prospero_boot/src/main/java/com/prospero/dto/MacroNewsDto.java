package com.prospero.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonIgnoreProperties(ignoreUnknown = true)
public class MacroNewsDto {

    private String uuid;
    private String title;
    private String description;
    private String url;
    private String source;

    @JsonProperty("published_at")
    private String publishedAt;

    @JsonProperty("sentiment_score")
    private Double sentimentScore;

    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class NewsEntity {
        @JsonProperty("sentiment_score")
        public Double sentimentScore;
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class RawNewsItem {
        public String uuid;
        public String title;
        public String description;
        public String url;
        public String source;

        @JsonProperty("published_at")
        public String publishedAt;

        public List<NewsEntity> entities;

        public MacroNewsDto toDto() {
            Double sentiment = null;
            if (entities != null && !entities.isEmpty() && entities.get(0).sentimentScore != null) {
                sentiment = entities.get(0).sentimentScore;
            }

            return MacroNewsDto.builder()
                    .uuid(uuid)
                    .title(title)
                    .description(description)
                    .url(url)
                    .source(source)
                    .publishedAt(publishedAt)
                    .sentimentScore(sentiment)
                    .build();
        }
    }
}
