from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl

from .config import NORMALIZED_COLUMNS


@dataclass
class QualityReport:
    row_count: int
    blocking: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    completeness: dict[str, float] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.blocking

    def summary(self) -> str:
        return f"{self.row_count} lignes, {len(self.blocking)} blocage(s), {len(self.warnings)} avertissement(s)"


def validate_normalized(df: pl.DataFrame, period_start: int | None = None, period_end: int | None = None) -> QualityReport:
    report = QualityReport(row_count=df.height)
    missing = [column for column in NORMALIZED_COLUMNS if column not in df.columns]
    if missing:
        report.blocking.append(f"Colonnes normalisees absentes: {', '.join(missing)}")
        return report
    if df.filter(pl.col("count") < 0).height:
        report.blocking.append("Effectifs negatifs detectes")
    if df.filter(pl.col("rank") <= 0).height:
        report.warnings.append("Rangs nuls ou negatifs detectes")
    if df.filter(pl.col("count").is_null() & (pl.col("suppressed") == False)).height:
        report.warnings.append("Donnees absentes non masquees: affichage Non disponible")
    if df.filter(pl.col("count").is_null() & (pl.col("suppressed") == True)).height:
        report.warnings.append("Donnees masquees conservees en null, jamais converties en zero")
    if period_start is not None and df.filter(pl.col("year") < period_start).height:
        report.warnings.append("Annees avant la periode declaree")
    if period_end is not None and df.filter(pl.col("year") > period_end).height:
        report.warnings.append("Annees apres la periode declaree")
    key = ["source_id", "country_code", "year", "first_name_original", "sex", "geographic_level", "geographic_code"]
    dupes = df.group_by(key).len().filter(pl.col("len") > 1)
    if dupes.height:
        report.warnings.append(f"Doublons detectes sur la cle statistique: {dupes.height}")
    report.completeness = {column: 1 - (df[column].null_count() / max(df.height, 1)) for column in NORMALIZED_COLUMNS}
    return report

