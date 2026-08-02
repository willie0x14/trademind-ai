from __future__ import annotations

from collections import Counter

from trademind.models.enums import ConfidenceLabel
from trademind.services.retrieval import RetrievedTrade
from trademind.services.statistics import CandidateStatistics


def build_candidate_explanation(
    *,
    asset: str,
    statistics: CandidateStatistics,
    matches: list[RetrievedTrade],
) -> str:
    if statistics.sample_size == 0:
        return (
            f"目前找不到足夠的 {asset} 相似歷史交易。先把這次候選交易當作規則與紀律檢查，"
            "不要把系統輸出解讀成進場建議。"
        )

    rate_text = (
        f"平滑後條件式勝率估計約 {statistics.estimated_win_rate:.1%}"
        if statistics.estimated_win_rate is not None
        else "目前無法估計勝率"
    )
    interval_text = ""
    if statistics.interval_low is not None and statistics.interval_high is not None:
        interval_text = (
            f"，不確定區間約 {statistics.interval_low:.1%}–{statistics.interval_high:.1%}"
        )

    mistakes = Counter(tag for match in matches for tag in match.mistake_tags)
    common_mistakes = ", ".join(tag for tag, _ in mistakes.most_common(3)) or "未標記"
    r_text = (
        f"相似樣本平均為 {statistics.average_r:+.2f}R"
        if statistics.average_r is not None
        else "相似樣本缺少完整 R 資料"
    )

    confidence_text = {
        ConfidenceLabel.INSUFFICIENT: "證據不足",
        ConfidenceLabel.LOW: "低信心",
        ConfidenceLabel.MEDIUM: "中等信心",
        ConfidenceLabel.HIGH: "較高信心",
    }[statistics.confidence]

    return (
        f"系統找到 {statistics.sample_size} 筆相似交易，{rate_text}{interval_text}；{r_text}。"
        f"目前可信度為「{confidence_text}」，常見錯誤標記為：{common_mistakes}。"
        "這是根據個人歷史樣本的條件式估計，不是市場預測，也不代表下一筆一定會照比例發生。"
    )
