import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ApiError } from '../api'
import type { GroupActivity, GroupDetail, GroupMember, PageResult, SessionSummary } from '../api'
import type { GroupPreview } from '../groupTypes'
import Groups from '../Groups'
import '../styles.css'
import '../groups.css'

const zone = 'America/Sao_Paulo'
function dayOf(timestamp: string) {
  return new Date(timestamp).toLocaleDateString('sv-SE', { timeZone: zone })
}

function previewService(): GroupPreview {
  const members: GroupMember[] = ['Camila Costa', 'Bruno Almeida', 'Luana Martins', 'Rafael Souza', 'Beatriz Lima'].map((name, index) => ({
    id: index + 1, display_name: name, is_responsible: index === 0,
  }))
  const me = members[2]
  const mainGroup: GroupDetail = {
    id: 1, name: 'Clube do Ferro', description: 'Treinos, check-ins e incentivo entre amigos.',
    is_responsible: false, members,
  }
  const groups: GroupDetail[] = [mainGroup, {
    id: 2, name: 'Treino da manhã', description: 'Para quem começa o dia na academia.',
    is_responsible: false, members: [me, members[4]],
  }]
  const now = new Date()
  const localToday = dayOf(now.toISOString())
  const todayNumber = Number(localToday.slice(-2))
  function onRecentDay(ago: number) {
    const day = String(Math.max(1, todayNumber - ago)).padStart(2, '0')
    return `${localToday.slice(0, 7)}-${day}T17:00:00-03:00`
  }
  type PreviewPost = GroupActivity & { memberId: number; day: string; published_at: string }
  const posts = new Map<number, PreviewPost[]>(groups.map(group => [group.id, []]))
  let nextPostId = 1
  function add(groupId: number, member: GroupMember, day: string, published: string,
    caption: string, completed: string | null, photo: string | null) {
    const post: PreviewPost = {
      id: nextPostId++, memberId: member.id, day, display_name: member.display_name,
      is_own: member.id === me.id, completed_at: completed, published_at: published,
      caption, photo_url: photo, workout_linked: !!completed,
    }
    posts.get(groupId)!.push(post)
  }
  const exampleDays = [[1, 6, 11, 17], [2, 8, 15], [3, 10, 14], [4, 12], []]
  exampleDays.forEach((days, index) => {
    const timestamps = [...new Set(days.map(onRecentDay))]
    timestamps.forEach((at, activityIndex) => {
      const caption = activityIndex === 0 ? ['Treino feito! Mais um dia de constância.', '', 'Check-in da manhã, antes do café.', '', ''][index] : ''
      add(mainGroup.id, members[index], dayOf(at), at, caption, at, null)
    })
  })

  const sessions: SessionSummary[] = ['Push · Peito e tríceps', 'Pernas', 'Pull · Costas e bíceps'].map((name, index) => {
    const at = index === 0 ? now.toISOString() : onRecentDay(index === 1 ? 2 : 3)
    return {
      id: 101 + index, source_workout: index + 1, workout_name: name, status: 'completed',
      started_at: new Date(Date.parse(at) - 45 * 60_000).toISOString(),
      ended_at: at, duration_seconds: 2700, revision: 1,
    }
  })

  function group(id: number) {
    const result = groups.find(item => item.id === id)
    if (!result) throw new ApiError(404, { detail: 'Grupo de exemplo não encontrado.' })
    return result
  }
  function paginate<T>(rows: T[], page: number, size: number): PageResult<T> {
    const start = (page - 1) * size
    return { count: rows.length, next: start + size < rows.length ? 'next' : null, previous: page > 1 ? 'previous' : null, results: rows.slice(start, start + size) }
  }
  return {
    async groups() { return groups },
    async group(id) { return group(id) },
    async feed(id, page) {
      group(id)
      const sorted = [...posts.get(id)!].sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at) || b.id - a.id)
      const pageData = paginate(sorted, page, 4)
      return { ...pageData, results: pageData.results.map(({ day: _day, memberId: _memberId, ...post }) => post) }
    },
    async sessions(_signal, page) { return paginate(sessions, page, 2) },
    async publish(id, draft) {
      group(id)
      const session = sessions.find(item => item.id === draft.sessionId)
      const published = new Date().toISOString()
      const trainingDay = dayOf(session?.started_at ?? published)
      if (!draft.photo && !session) throw new ApiError(400, { detail: 'Escolha uma foto ou vincule um treino.' })
      if (posts.get(id)!.some(item => item.memberId === me.id && item.day === trainingDay)) {
        throw new ApiError(409, { detail: 'Você já fez check-in neste grupo nesse dia de treino.' })
      }
      const photo = draft.photo ? URL.createObjectURL(draft.photo) : null
      add(id, me, trainingDay, published, draft.caption, session?.ended_at ?? null, photo)
    },
    async remove(id, activityId) {
      group(id)
      const list = posts.get(id)!
      const index = list.findIndex(item => item.id === activityId && item.is_own)
      if (index === -1) throw new ApiError(404, { detail: 'Publicação indisponível.' })
      const [removed] = list.splice(index, 1)
      if (removed.photo_url) URL.revokeObjectURL(removed.photo_url)
    },
    async ranking(id, month) {
      const groupMembers = group(id).members
      const list = posts.get(id)!
      const tallies = groupMembers.map(member => ({
        member_id: member.id, display_name: member.display_name,
        check_in_days: new Set(list.filter(item => item.memberId === member.id && item.day.startsWith(month + '-')).map(item => item.day)).size,
      })).sort((a, b) => b.check_in_days - a.check_in_days || a.display_name.localeCompare(b.display_name, 'pt-BR'))
      let position = 1
      return tallies.map((entry, index) => {
        if (index && entry.check_in_days !== tallies[index - 1].check_in_days) position = index + 1
        return { ...entry, rank: position }
      })
    },
  }
}

if (import.meta.env.DEV) {
  const demo = previewService()
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <div className="app app--signed-in">
        <header className="site-header">
          <span className="brand"><span className="brand-mark" aria-hidden="true">IB</span><span>Iron <span className="brand-accent">Book</span></span></span>
          <span className="group-demo-label">Prévia local</span>
        </header>
        <main><Groups initialId={null} demo={demo} onSessionExpired={() => undefined} /></main>
      </div>
    </StrictMode>,
  )
}
