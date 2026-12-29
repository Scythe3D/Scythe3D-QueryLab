import { Link } from 'react-router-dom'

export default function HomePage() {
  return (
    <div className="page-inner">
      <section className="page-header">
        <div>
          <div className="eyebrow">Scythe3D Portfolio · App 03</div>
          <h1>QueryLab</h1>
          <p>A local-first SQL development and database exploration environment for SQLite. Inspect schemas, execute bounded queries, analyze plans, save work, and practice progressive SQL exercises without cloud services.</p>
        </div>
        <div className="toolbar">
          <Link className="button primary" to="/workspace">Open workspace</Link>
          <Link className="button" to="/learn">Start learning</Link>
        </div>
      </section>
      <section className="grid cols-3">
        <article className="card card-pad">
          <h2 className="section-title">SQLite workspace</h2>
          <p className="muted">Create or import managed SQLite databases, browse tables and views, inspect columns, keys, indexes, relationships, and previews.</p>
        </article>
        <article className="card card-pad">
          <h2 className="section-title">Real query engine</h2>
          <p className="muted">Execute SQLite SQL with write confirmation, transaction rollback, timing, row caps, EXPLAIN QUERY PLAN, CSV export, history, and saved queries.</p>
        </article>
        <article className="card card-pad">
          <h2 className="section-title">Guided practice</h2>
          <p className="muted">Ten progressive exercises evaluate actual query results rather than exact SQL strings, with hints and explicit solution reveal.</p>
        </article>
      </section>
      <section className="card card-pad" style={{ marginTop: 18 }}>
        <h2 className="section-title">Local boundaries</h2>
        <p className="muted">QueryLab stores application metadata under <code>backend/data/app.sqlite3</code> and managed database files under <code>backend/data/databases</code>. User SQL can only target registered database files inside QueryLab-managed storage. Sample and exercise datasets are generated locally with fictional data.</p>
      </section>
    </div>
  )
}
