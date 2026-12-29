const reais = new Intl.NumberFormat('pt-BR', {style:'currency', currency:'BRL'})

/** Format backend decimal strings without losing cents through Number. */
export function currency(value:string|null|undefined):string {
  if (value == null) return 'Indisponível'
  const parts = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(value)
  if (!parts) return 'Indisponível'
  const [, sign, whole, fraction = ''] = parts
  const integer = BigInt(whole)
  // Number -0 is exact and preserves the minus sign for amounts such as -0.01.
  const signed = sign === '-' ? (integer === 0n ? -0 : -integer) : integer
  return reais.formatToParts(signed).map(part =>
    part.type === 'fraction' ? fraction.padEnd(2, '0') : part.value).join('')
}
