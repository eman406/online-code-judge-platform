export default function Select({ id, label, options, className = '', ...props }) {
  return <div className={`field ${className}`.trim()}>{label && <label className="field__label" htmlFor={id}>{label}</label>}<select className="field__control field__select" id={id} {...props}>{options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></div>
}
