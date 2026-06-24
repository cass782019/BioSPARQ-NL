import React from 'react'

// Strip de badges que resume as melhorias da v2 ACIONADAS na consulta atual.
// Lê apenas campos que o backend já retorna em `xai` — não altera resultados
// nem faz chamadas novas. Cada badge tem tooltip (title) explicando a melhoria.

const styles = {
  wrapper: {
    background: '#f1f6ff',
    border: '1px solid #d6e4ff',
    borderRadius: '10px',
    padding: '10px 12px',
    marginBottom: '14px',
  },
  heading: {
    fontSize: '11px',
    fontWeight: 700,
    color: '#1a73e8',
    textTransform: 'uppercase',
    letterSpacing: '0.5px',
    marginBottom: '8px',
  },
  row: {
    display: 'flex',
    flexWrap: 'wrap',
    gap: '6px',
  },
  badge: {
    display: 'inline-flex',
    alignItems: 'center',
    gap: '5px',
    padding: '4px 10px',
    borderRadius: '14px',
    fontSize: '12px',
    fontWeight: 600,
    lineHeight: 1.2,
    cursor: 'default',
    border: '1px solid transparent',
  },
  icon: { fontSize: '13px' },
  // paletas por melhoria
  ner: { background: '#e8f0fe', color: '#1967d2', borderColor: '#c2d7fb' },
  fewshot: { background: '#f3e8fd', color: '#8430ce', borderColor: '#e3cdfb' },
  validOk: { background: '#e6f4ea', color: '#137333', borderColor: '#ceead6' },
  validBad: { background: '#fce8e6', color: '#c5221f', borderColor: '#f6c9c5' },
  fixOn: { background: '#fef7e0', color: '#b06000', borderColor: '#fde293' },
  fixOff: { background: '#f1f3f4', color: '#5f6368', borderColor: '#dadce0' },
  time: { background: '#e8eaed', color: '#3c4043', borderColor: '#dadce0' },
}

export default function ImprovementsBar({ data }) {
  if (!data) return null

  const entities = data.entities || data.ner_entities || []
  const examples = data.examples_used || data.examples || data.similar_examples || []
  const validation = data.validation || null
  // backend: attempts = total tentativas incluindo a inicial -> correcoes = attempts - 1
  const attempts = data.attempts ?? data.retries ?? null
  const corrections = attempts != null ? Math.max(0, attempts - 1) : null
  const timing = data.timing || null
  const total = timing && (timing.total_s ?? timing.total)

  const isValid = validation
    ? validation.valid === true || validation.status === 'valid'
    : null
  const errCount = validation ? (validation.errors || []).length : 0

  const badges = []

  // NER biomedico (scispaCy)
  badges.push({
    key: 'ner',
    style: styles.ner,
    icon: '\u{1F9EC}',
    text: `NER ${entities.length} entidade${entities.length === 1 ? '' : 's'}`,
    title: 'Reconhecimento de entidades biomedicas (scispaCy) antes de gerar a consulta.',
  })

  // Few-shot via FAISS
  badges.push({
    key: 'fewshot',
    style: styles.fewshot,
    icon: '\u{1F4DA}',
    text: `Few-shot ${examples.length} exemplo${examples.length === 1 ? '' : 's'}`,
    title: 'Exemplos similares recuperados por embeddings (FAISS) para guiar o LLM.',
  })

  // Validacao de esquema T1
  if (isValid !== null) {
    badges.push({
      key: 'valid',
      style: isValid ? styles.validOk : styles.validBad,
      icon: isValid ? '✅' : '❌',
      text: isValid ? 'Validacao T1: valida' : `Validacao T1: ${errCount} erro${errCount === 1 ? '' : 's'}`,
      title: 'Validacao de sintaxe + esquema ontologico (camada T1) sobre a consulta gerada.',
    })
  }

  // Loop de autocorrecao
  if (corrections !== null) {
    const fixed = corrections > 0
    badges.push({
      key: 'fix',
      style: fixed ? styles.fixOn : styles.fixOff,
      icon: '\u{1F501}',
      text: fixed
        ? `Autocorrecao: ${corrections} passo${corrections === 1 ? '' : 's'}`
        : 'Autocorrecao: 1a tentativa',
      title: 'Loop que reescreve a consulta a partir do feedback da validacao ate ficar valida.',
    })
  }

  // Tempo total
  if (total != null) {
    badges.push({
      key: 'time',
      style: styles.time,
      icon: '⚡',
      text: `${Number(total).toFixed(1)}s total`,
      title: 'Tempo total do pipeline (NER + recuperacao + LLM + validacao + execucao).',
    })
  }

  return (
    <div style={styles.wrapper}>
      <div style={styles.heading}>Melhorias v2 acionadas nesta consulta</div>
      <div style={styles.row}>
        {badges.map((b) => (
          <span key={b.key} style={{ ...styles.badge, ...b.style }} title={b.title}>
            <span style={styles.icon}>{b.icon}</span>
            {b.text}
          </span>
        ))}
      </div>
    </div>
  )
}
