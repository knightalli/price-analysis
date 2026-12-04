import io
from typing import Annotated

import pandas as pd
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import ValidationError

from price_analysis.analysis import analyze
from price_analysis.exceptions import AnalysisError, PriceLoadError
from price_analysis.loaders import load_price_list
from price_analysis.matching import matching_products
from price_analysis.models import AnalysedProduct, LoadResult
from price_analysis.report import ReportBuilder
from price_analysis.rules import PricingRules
from price_analysis.stats import comparisons_frame, competitor_summary


def run_analysis(
        own: UploadFile,
        competitors: list[UploadFile],
        rules: PricingRules | None = None,
) -> tuple[list[AnalysedProduct], set[str], list[str], pd.DataFrame]:
    """Общий пайплайн"""
    rules = rules or PricingRules()

    own_result = load_price_list(own.file, own.filename or "uploaded.csv")

    comp_results: dict[str, LoadResult] = {}
    comp_warnings: list[str] = []
    for index, comp_file in enumerate(competitors):
        name = comp_file.filename or f"competitor_{index}.csv"
        try:
            comp_results[name] = load_price_list(comp_file.file, name)
        except PriceLoadError as exc:
            comp_warnings.append(str(exc))

    matched, unmatched = matching_products(own_result, comp_results)

    warnings = own_result.warnings + comp_warnings + [
        warning
        for comp_result in comp_results.values()
        for warning in comp_result.warnings
    ]
    return analyze(matched, rules), unmatched, warnings, comparisons_frame(matched)


def create_app() -> FastAPI:
    """
    Роуты и обработчики всего приложения
    :return: app
    """
    app = FastAPI(
        title = "Анализ цен",
        version = "1.0.0",
        description = "Динамическое ценообразование и анализ конкурентов"
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse("web/index.html")

    @app.post("/analyze/report")
    def report_endpoint(
            own: UploadFile,
            competitors: Annotated[list[UploadFile], File()],
    ) -> StreamingResponse:
        """Скачивания excel-файла с отчетом"""
        products, unmatched, warnings, frame = run_analysis(own, competitors)
        buf = io.BytesIO()
        pd.DataFrame([p.model_dump() for p in products]).to_excel(buf, index=False)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument"
                       ".spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=report.xlsx"},
        )

    @app.exception_handler(AnalysisError)
    async def analysis_error_handler(request:Request, exc: AnalysisError) -> JSONResponse:
        return JSONResponse(status_code = 422, content = {"detail": str(exc)})

    @app.post("/analyze")
    def analyze_endpoint(
            own: UploadFile,
            competitors: Annotated[list[UploadFile], File()],
            rules_json: Annotated[str, Form()] = "{}",
    ) -> dict:
        """Метод вызова анализа цен и вывод отчета"""
        try:
            rules = PricingRules.model_validate_json(rules_json)
        except ValidationError as exc:
            raise PriceLoadError("rules_json", "некорректные правила") from exc
        products, unmatched, warnings, frame = run_analysis(own, competitors, rules)

        with ReportBuilder() as rb:
            rb.report["products"] = [
                product.model_dump() for product in products]
            rb.report["unmatched"] = sorted(unmatched)
            rb.report["warnings"] = warnings
            rb.report["competitors"] = competitor_summary(frame, rules)
            report = rb.report

        return report

    return app

app = create_app()