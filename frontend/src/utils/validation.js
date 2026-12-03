import { todayInput } from './format'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export const validators = {
  required: (value, label = 'This field') =>
    !value || !String(value).trim() ? `${label} is required` : null,

  email: (value) => {
    if (!value || !value.trim()) return 'Email is required'
    return EMAIL_PATTERN.test(value.trim()) ? null : 'Enter a valid email address'
  },

  password: (value) => {
    if (!value) return 'Password is required'
    if (value.length < 8) return 'Password must be at least 8 characters'
    if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) {
      return 'Password must contain at least one letter and one digit'
    }
    return null
  },

  minLength: (value, min, label = 'This field') =>
    value && value.trim().length < min ? `${label} must be at least ${min} characters` : null,

  maxLength: (value, max, label = 'This field') =>
    value && value.length > max ? `${label} must be at most ${max} characters` : null,

  notPastDate: (value) => (value && value < todayInput() ? 'Due date cannot be in the past' : null),
}

/** Runs a `{ field: () => errorOrNull }` map and returns only the failing fields. */
export function runValidation(rules) {
  return Object.fromEntries(
    Object.entries(rules)
      .map(([field, rule]) => [field, rule()])
      .filter(([, error]) => error),
  )
}
