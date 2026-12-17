import Testing
@testable import LithosAIBar

@Test func rollsUpDailyAndModelSpend() throws {
    typealias Report = LithosAIClient.SpendReport
    let report = Report(days: [
        .init(day: "2026-01-02", modelId: "A", nanos: 500_000_000,
              inputTokens: 10, cachedTokens: 2, outputTokens: 1),
        .init(day: "2026-01-01", modelId: "B", nanos: 250_000_000,
              inputTokens: 7, cachedTokens: 1, outputTokens: 3),
        .init(day: "2026-01-01", modelId: "A", nanos: 1_000_000_000,
              inputTokens: 20, cachedTokens: 4, outputTokens: 5)
    ], start: "2026-01-01", end: "2026-01-02")

    let days = LithosAIClient.dayTotals(from: report)
    #expect(days.map(\.day) == ["2026-01-01", "2026-01-02"])
    #expect(days.map(\.cost) == [1.25, 0.5])
    #expect(days.first?.totalTokens == 40)
    let models = LithosAIClient.modelTotals(from: report)
    #expect(models.map(\.modelId) == ["A", "B"])
    #expect(models.map(\.cost) == [1.5, 0.25])
    #expect(models.first?.cachedTokens == 6)
}
