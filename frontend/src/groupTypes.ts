import type { ActivityPage, FriendGroup, GroupDetail, PageResult, SessionSummary } from './api'

export type CheckInDraft = { photo: File | null; caption: string; sessionId: number | null }
export type RankingRow = {
  member_id: number; display_name: string; photo_url?: string | null; rank: number; check_in_days: number
}

// A prévia injeta este serviço. O app autenticado usa os endpoints em api.ts.
export type GroupPreview = {
  groups: () => Promise<FriendGroup[]>
  group: (id: number) => Promise<GroupDetail>
  feed: (id: number, page: number) => Promise<ActivityPage>
  sessions: (signal: AbortSignal, page: number) => Promise<PageResult<SessionSummary>>
  publish: (groupId: number, draft: CheckInDraft) => Promise<void>
  remove: (groupId: number, activityId: number) => Promise<void>
  ranking: (groupId: number, month: string) => Promise<RankingRow[]>
}
