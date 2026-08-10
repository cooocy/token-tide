import client from '@/api/client';

export type TokenUsageTool = 'claude' | 'codex' | 'opencode' | 'pi';

export interface TokenUsageTotals {
  event_count: number;
  input_tokens: number;
  output_tokens: number;
  cache_creation_tokens: number;
  cache_read_tokens: number;
  reasoning_tokens: number;
  total_tokens: number;
}

export interface TokenUsageToolSummary extends TokenUsageTotals {
  tool: TokenUsageTool;
}

export interface TokenUsageDay {
  date: string;
  total_tokens: number;
  tools: Record<TokenUsageTool, number>;
}

export interface TokenUsageModelSummary {
  model: string;
  event_count: number;
  total_tokens: number;
}

export interface TokenUsageSummary {
  start_time: string;
  end_time: string;
  timezone_offset_minutes: number;
  totals: TokenUsageTotals;
  tools: TokenUsageToolSummary[];
  timeline: TokenUsageDay[];
  models: TokenUsageModelSummary[];
}

export interface TokenUsageOverview {
  totals: TokenUsageTotals;
  tools: TokenUsageToolSummary[];
  models: TokenUsageModelSummary[];
}

export interface TokenUsageCalendarDay {
  date: string;
  event_count: number;
  total_tokens: number;
}

export interface TokenUsageCalendar {
  start_date: string;
  end_date: string;
  timezone: string;
  available_years: number[];
  days: TokenUsageCalendarDay[];
}

export interface TokenUsageSummaryQuery {
  startTime: string;
  endTime: string;
  timezoneOffsetMinutes: number;
  timezone?: string;
  tool?: TokenUsageTool;
}

export interface TokenUsageTotalsQuery {
  tool?: TokenUsageTool;
}

export interface TokenUsageCalendarQuery {
  startDate: string;
  endDate: string;
  timezone: string;
}

function normalizeModelName(model: string): string {
  const separatorIndex = model.lastIndexOf('/');
  if (separatorIndex < 0) {
    return model;
  }
  const normalizedName = model.slice(separatorIndex + 1).trim();
  return normalizedName || model;
}

function normalizeModelUsage<T extends { models: TokenUsageModelSummary[] }>(
  usage: T,
): T {
  const modelsByName = new Map<
    string,
    TokenUsageModelSummary & { firstIndex: number }
  >();
  usage.models.forEach((model, index) => {
    const modelName = normalizeModelName(model.model);
    const existingModel = modelsByName.get(modelName);
    if (existingModel) {
      existingModel.event_count += model.event_count;
      existingModel.total_tokens += model.total_tokens;
      return;
    }
    modelsByName.set(modelName, {
      ...model,
      model: modelName,
      firstIndex: index,
    });
  });

  const models = [...modelsByName.values()]
    .sort((left, right) => (
      right.total_tokens - left.total_tokens
      || left.firstIndex - right.firstIndex
    ))
    .map((model) => ({
      model: model.model,
      event_count: model.event_count,
      total_tokens: model.total_tokens,
    }));
  return { ...usage, models };
}

export function findTokenUsageSummary(
  query: TokenUsageSummaryQuery,
): Promise<TokenUsageSummary> {
  return client
    .get<unknown, TokenUsageSummary>('/token-usage/summary', {
      params: {
        tool: query.tool,
        'start-time': query.startTime,
        'end-time': query.endTime,
        'timezone-offset-minutes': query.timezoneOffsetMinutes,
        timezone: query.timezone,
      },
    })
    .then(normalizeModelUsage);
}

export function findTokenUsageOverview(): Promise<TokenUsageOverview> {
  return client
    .get<unknown, TokenUsageOverview>('/token-usage/overview')
    .then(normalizeModelUsage);
}

export function findTokenUsageCalendar(
  query: TokenUsageCalendarQuery,
): Promise<TokenUsageCalendar> {
  return client.get<unknown, TokenUsageCalendar>('/token-usage/calendar', {
    params: {
      'start-date': query.startDate,
      'end-date': query.endDate,
      timezone: query.timezone,
    },
  });
}

export function findTokenUsageTotals(
  query: TokenUsageTotalsQuery = {},
): Promise<TokenUsageTotals> {
  return client.get<unknown, TokenUsageTotals>('/token-usage/totals', {
    params: {
      tool: query.tool,
    },
  });
}
