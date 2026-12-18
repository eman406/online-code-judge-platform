export default function Button({ as: Component = 'button', children, variant = 'primary', size = 'medium', className = '', type = 'button', ...props }) {
  return <Component className={`button button--${variant} button--${size} ${className}`.trim()} {...(Component === 'button' ? { type } : {})} {...props}>{children}</Component>
}
