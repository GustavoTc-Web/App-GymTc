import { useState } from 'react'
import type { ActivityPage } from './api'

export function GroupAvatar({ name, photo, color, profile = false }: { name: string; photo?: string | null; color: number; profile?: boolean }) {
  const [failed, setFailed] = useState<string | null>(null)
  const initials = name.trim().split(/\s+/).filter(Boolean).slice(0, 2).map(part => Array.from(part)[0]).join('').toLocaleUpperCase('pt-BR')
  return <span className={`group-avatar group-avatar--${color % 4}${profile ? ' group-avatar--profile' : ''}`} aria-hidden="true">
    {photo && photo !== failed ? <img src={photo} alt="" onError={() => setFailed(photo)} /> : initials || 'IB'}
  </span>
}

export function groupTime(value: string) {
  return new Date(value).toLocaleString('pt-BR', { dateStyle: 'medium', timeStyle: 'short' })
}

export default function GroupFeed({ activity, page, busy, onPage, onRemove }: {
  activity: ActivityPage
  page: number
  busy: boolean
  onPage: (page: number) => void
  onRemove: (id: number) => void
}) {
  return <section className="group-feed" aria-labelledby="activity-title">
    <h2 id="activity-title">Feed</h2>
    {activity.results.length === 0 ? <p className="group-empty">Nenhuma publicação por aqui. Faça o primeiro check-in do grupo.</p> : <>
      <ul className="group-feed-list">{activity.results.map(item => {
        const published = item.published_at ?? item.completed_at
        const linked = item.workout_linked ?? !!item.completed_at
        return <li key={item.id}><article className="group-feed-post" aria-label={`Publicação de ${item.display_name}`}>
          <header className="group-post-header">
            <GroupAvatar name={item.display_name} photo={item.author_photo_url} color={item.display_name.length} />
            <div className="group-post-author"><strong>{item.display_name}</strong>
              {published && <time dateTime={published}>{groupTime(published)}</time>}
            </div>
            {item.is_own && <details className="group-post-menu" onKeyDown={event => {
              if (event.key === 'Escape') {
                event.currentTarget.open = false
                event.currentTarget.querySelector('summary')?.focus()
              }
            }}>
              <summary aria-label={`Ações da publicação de ${item.display_name}`}>···</summary>
              <div><button type="button" disabled={busy} onClick={event => {
                const menu = event.currentTarget.closest('details')
                if (menu) { menu.open = false; menu.querySelector('summary')?.focus() }
                onRemove(item.id)
              }}>Remover publicação</button></div>
            </details>}
          </header>
          {item.caption && <p className="group-post-caption">{item.caption}</p>}
          {item.photo_url && <img className="group-post-photo" src={item.photo_url} alt={`Foto do check-in de ${item.display_name}`} loading="lazy" />}
          {linked && <p className="group-post-workout"><span aria-hidden="true">✓</span> Treino concluído</p>}
        </article></li>
      })}</ul>
      {(activity.previous || activity.next) && <div className="group-actions group-feed-pages" aria-label="Paginação das publicações">
        <button type="button" className="button button--secondary" disabled={!activity.previous || busy} onClick={() => onPage(page - 1)}>Anterior</button>
        <span role="status">Página {page}</span>
        <button type="button" className="button button--secondary" disabled={!activity.next || busy} onClick={() => onPage(page + 1)}>Próxima</button>
      </div>}
    </>}
  </section>
}
