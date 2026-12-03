/**
 * What a task still needs before it can be marked Completed (mirrors the `task:complete`
 * policy: an assignee plus a description and due date). The API remains the authority;
 * this only lets the UI explain a refusal before sending the request.
 */
export function missingForCompletion(task) {
  const missing = []
  if (!task.assignee) missing.push('assignee')
  if (!task.description) missing.push('description')
  if (!task.due_date) missing.push('due date')
  return missing
}
