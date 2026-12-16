import brandIcon from './assets/iron-book-icon.png'
import { version } from '../package.json'
import Icon from './Icon'

export function Brand() {
  return <span className="brand">
    <img className="brand-mark" src={brandIcon} alt="" width={40} height={40} />
    <span className="brand-name" role="img" aria-label="Iron Book">
      <svg className="brand-dumbbell" viewBox="0 0 10 18" fill="currentColor" aria-hidden="true" focusable="false">
        <rect x="4" y="2" width="2" height="14" rx="1" />
        <rect width="10" height="3.5" rx="1" />
        <rect y="14.5" width="10" height="3.5" rx="1" />
      </svg>ron <span className="brand-accent">Book</span>
    </span>
  </span>
}

export function About() {
  return <section className="account-page about-page" aria-labelledby="about-title">
    <h1 id="about-title" className="page-title">Sobre o Iron Book</h1>
    <div className="account-panel">
      <Brand />
      <p>Organize sua semana, registre seus treinos de musculação e cardio e acompanhe sua evolução. Compartilhe check-ins nos seus grupos privados.</p>
      <p className="secondary">Versão web {version}</p>
      <div className="author">
        <span>Desenvolvido por Gustavo Tecedora Cândido</span>
        <nav aria-label="Perfis do desenvolvedor">
          <a href="https://github.com/GustavoTc-Web" target="_blank" rel="noopener noreferrer">GitHub <Icon name="next" size={16} /></a>
          <a href="https://www.linkedin.com/in/gustavo-tecedora-candido-b091b7357/" target="_blank" rel="noopener noreferrer">LinkedIn <Icon name="next" size={16} /></a>
        </nav>
      </div>
    </div>
    <a href="#/meus-treinos">Voltar a Meus treinos</a>
  </section>
}
