// Browser walkthrough of the User A / User B workflow against a running stack.
// Uses the locally installed Google Chrome (override with E2E_BROWSER_CHANNEL).
import { chromium } from 'playwright-core'

const BASE = process.env.BASE_URL || 'http://localhost:3000'
const SHOTS = process.env.SHOTS || '../docs/screenshots'
const stamp = Date.now().toString(36)
const alice = { name: 'Alice Owner', email: `alice.${stamp}@example.com`, password: 'Secret123' }
const bob = { name: 'Bob Member', email: `bob.${stamp}@example.com`, password: 'Secret123' }

const problems = []
const browser = await chromium.launch({
  channel: process.env.E2E_BROWSER_CHANNEL || 'chrome',
  headless: true,
})
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
const page = await context.newPage()
page.on('pageerror', (err) => problems.push(`pageerror: ${err.message}`))
page.on('console', (msg) => {
  if (msg.type() === 'error' && !/Failed to load resource/.test(msg.text())) {
    problems.push(`console: ${msg.text()}`)
  }
})

process.on('uncaughtException', async (err) => {
  await page.screenshot({ path: '/tmp/e2e-failure.png', fullPage: true }).catch(() => {})
  console.error(err.message)
  await browser.close()
  process.exit(1)
})

const step = (label) => console.log(`- ${label}`)
const shot = async (name) => {
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(300) // let CSS transitions (nav highlight, tabs) settle
  await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true })
}

/** Drags `source` onto `target` with real pointer events (what @dnd-kit listens to). */
async function drag(source, target) {
  await page.waitForLoadState('networkidle')
  await source.scrollIntoViewIfNeeded()
  await page.waitForTimeout(200) // let layout settle after data loads
  await source.hover()
  const from = await source.boundingBox()
  const to = await target.boundingBox()
  const hit = await page.evaluate(
    ([x, y]) => document.elementFromPoint(x, y)?.closest('button')?.getAttribute('aria-label'),
    [from.x + from.width / 2, from.y + from.height / 2],
  )
  if (!hit?.startsWith('Move task')) console.log('  ! drag handle not under pointer:', hit, JSON.stringify(from))
  await page.mouse.down()
  await page.mouse.move(from.x + from.width / 2 + 12, from.y + from.height / 2 + 12, { steps: 6 })
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 20 })
  await page.mouse.up()
}
const toast = async (text) => page.getByRole('status').filter({ hasText: text }).first().waitFor()

async function register(user) {
  await page.goto(`${BASE}/register`)
  await page.getByLabel('Full name').fill(user.name)
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel(/^Password/).fill(user.password)
  await page.getByLabel('Confirm password').fill(user.password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByText('Account created. Please log in.').waitFor()
}

async function login(user) {
  await page.goto(`${BASE}/login`)
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Password').fill(user.password)
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.waitForURL('**/dashboard')
}

async function logout() {
  await page.getByRole('button', { name: 'Logout' }).first().click()
  await page.waitForURL('**/login')
}

step('client-side validation on register')
await page.goto(`${BASE}/register`)
await page.getByRole('button', { name: 'Create account' }).click()
await page.getByText('Name is required').waitFor()
await page.getByText('Email is required').waitFor()
await shot('01-register-validation')

step('register User A and User B')
await register(alice)
await register(bob)

step('invalid login shows error')
await page.goto(`${BASE}/login`)
await page.getByLabel('Email').fill(alice.email)
await page.getByLabel('Password').fill('Wrong12345')
await page.getByRole('button', { name: 'Log in' }).click()
await page.getByText('Invalid email or password').waitFor()
await shot('02-login-error')

step('User A logs in, sees empty dashboard')
await login(alice)
await page.getByText('No projects yet').waitFor()
await shot('03-dashboard-empty')

step('User A creates a project')
await page.getByRole('link', { name: 'Projects' }).first().click()
await page.getByRole('button', { name: '+ New project' }).click()
await page.getByRole('dialog').getByLabel('Project name').fill('Website Redesign')
await page.getByRole('dialog').getByLabel('Description').fill('Refresh the marketing site for Q1.')
await page.getByRole('dialog').getByRole('button', { name: 'Create project' }).click()
await page.waitForURL('**/projects/*')
await page.getByRole('heading', { name: 'Website Redesign' }).waitFor()
const projectPath = new URL(page.url()).pathname

step('User A adds User B as a member')
await page.getByLabel('Email of the user to add').fill(bob.email)
await page.getByRole('button', { name: 'Add', exact: true }).click()
await toast('was added to the project')
await page.getByText(bob.email).waitFor()

step('User A creates a task')
await page.getByRole('button', { name: '+ New task' }).click()
await page.getByRole('dialog').getByLabel('Title').fill('Design new landing page')
await page.getByRole('dialog').getByLabel('Priority').selectOption('High')
await page.getByRole('dialog').getByRole('button', { name: 'Create task' }).click()
await toast('created')
await page.getByRole('link', { name: 'Design new landing page' }).first().waitFor()

step('project activity timeline shows what happened, owner can open the audit log')
const timeline = page.getByRole('list', { name: 'Events' })
await timeline.getByText('Alice Owner created the project “Website Redesign”').waitFor()
await timeline.getByText(`Alice Owner added ${bob.name} to the project`).waitFor()
await timeline.getByText('Alice Owner created the task “Design new landing page”').waitFor()
await shot('04-project-details-owner')
await page.getByRole('tab', { name: 'Audit log' }).click()
await page.getByText('Only the project owner can see this.').waitFor()
await page.getByRole('list', { name: 'Events' }).getByText(/^IP /).first().waitFor()
await shot('11-audit-log-owner')
await page.getByRole('tab', { name: 'Activity' }).click()

step('User B logs in and sees the shared project')
await logout()
await login(bob)
await page.getByRole('link', { name: 'Projects' }).first().click()
await page.waitForURL(/\/projects$/)
await page.getByRole('link', { name: /^Website Redesign/ }).click()
await page.getByRole('heading', { name: 'Website Redesign' }).waitFor()
if (await page.getByRole('button', { name: 'Delete' }).count()) problems.push('member sees project Delete button')
await page.getByText('Only the project owner can add or remove members.').waitFor()
await page.getByRole('list', { name: 'Events' }).getByText('Alice Owner created the project').waitFor()
if (await page.getByRole('tab', { name: 'Audit log' }).count()) problems.push('member sees the Audit log tab')

step('User B creates a task assigned to themselves')
await page.getByRole('button', { name: '+ New task' }).click()
await page.getByRole('dialog').getByLabel('Title').fill('Write homepage copy')
await page.getByRole('dialog').getByLabel('Assignee').selectOption({ label: `${bob.name} (${bob.email})` })
await page.getByRole('dialog').getByRole('button', { name: 'Create task' }).click()
await toast('created')

step('board: drag between columns, completion rules, locked cards')
const column = (name) => page.getByRole('region', { name: `${name} column` })
const moveHandle = (title) => page.getByRole('button', { name: `Move task ${title}` })
await column('Todo').getByRole('link', { name: /Write homepage copy/ }).waitFor()
await drag(moveHandle('Write homepage copy'), column('In Progress'))
await toast('Moved “Write homepage copy” to In Progress')
await column('In Progress').getByRole('link', { name: /Write homepage copy/ }).waitFor()
await drag(moveHandle('Write homepage copy'), column('Completed'))
await toast("can't be completed yet")
await column('In Progress').getByRole('link', { name: /Write homepage copy/ }).waitFor()
await column('Todo').getByRole('img', { name: /Only the task creator or the assignee/ }).first().waitFor()
if (await moveHandle('Design new landing page').count()) problems.push('member can drag a task they cannot edit')
await shot('14-board')

step('cards and calendar views: reschedule by dragging, past days refused')
await page.getByRole('tab', { name: 'Cards' }).click()
await page.getByRole('link', { name: /Write homepage copy/ }).first().waitFor()
await shot('15-cards-view')
await page.getByRole('tab', { name: 'Calendar' }).click()
const unscheduled = page.getByRole('complementary', { name: 'Unscheduled tasks' })
await unscheduled.getByRole('link', { name: 'Write homepage copy' }).waitFor()
const todayCell = page.locator('[role="group"]:has(span.bg-indigo-600)')
await drag(moveHandle('Write homepage copy'), todayCell)
await toast('is now due')
await todayCell.getByRole('link', { name: 'Write homepage copy' }).waitFor()
await shot('16-calendar-view')
const firstCell = page.locator('[role="group"]').first()
if (!(await firstCell.locator('span.bg-indigo-600').count())) {
  await drag(moveHandle('Write homepage copy'), firstCell)
  await toast('cannot be in the past')
  await todayCell.getByRole('link', { name: 'Write homepage copy' }).waitFor()
}

step('search, filter, empty search state')
await page.waitForTimeout(600) // dnd-kit swallows a click that follows a drop immediately
await page.getByRole('tab', { name: 'List' }).click()
await page.getByRole('tab', { name: 'List', selected: true }).waitFor()
await page.getByLabel('Search tasks').fill('homepage')
await page.getByRole('cell', { name: /Write homepage copy/ }).waitFor()
await page.getByLabel('Search tasks').fill('zzz-no-match')
await page.getByText('No matching tasks').waitFor()
await page.getByRole('button', { name: 'Clear' }).click()
await page.getByLabel('Filter by priority').selectOption('High')
await page.getByRole('cell', { name: /Design new landing page/ }).waitFor()
await page.getByLabel('Filter by priority').selectOption('')

step('User B tries to complete a task that is missing required info')
await page.getByRole('link', { name: 'Write homepage copy' }).first().click()
await page.waitForURL('**/tasks/*')
await page.getByLabel('Change task status').selectOption('Completed')
await page.getByText('Cannot update task').waitFor()
await page.getByText(/missing|description/i).first().waitFor()
await shot('05-task-completion-blocked')

step('User B fills in required info, then completes the task')
await page.getByRole('button', { name: 'Edit' }).click()
await page.getByRole('dialog').getByLabel('Description').fill('Hero, features and pricing sections.')
await page.getByRole('dialog').getByLabel('Due date').fill('2030-01-15')
await page.getByRole('dialog').getByRole('button', { name: 'Save changes' }).click()
await toast('Task updated')
await page.getByLabel('Change task status').selectOption('Completed')
await toast('Status changed to Completed')
await shot('06-task-completed')

step('User B cannot edit a task they neither created nor are assigned to')
await page.goto(`${BASE}/my-tasks`)
await page.getByRole('tab', { name: 'All my projects' }).click()
await page.getByRole('link', { name: 'Design new landing page' }).first().click()
await page.waitForURL('**/tasks/*')
await page.getByText('Only the task creator or the assignee can change this task.').waitFor()
if (await page.getByRole('button', { name: 'Edit' }).count()) problems.push('unrelated member sees Edit')

step('User A returns: dashboard stats, owner permissions')
await logout()
await login(alice)
await page.getByText('Recently updated tasks').waitFor()
await shot('07-dashboard')

step('owner audit log records the denied completion attempt; account activity lists sign-ins')
await page.getByRole('link', { name: 'Projects' }).first().click()
await page.getByRole('link', { name: /^Website Redesign/ }).click()
await page.getByRole('heading', { name: 'Website Redesign' }).waitFor()
await page.getByRole('list', { name: 'Events' }).getByText(`${bob.name} moved “Write homepage copy” from In Progress to Completed`).waitFor()
await page.getByRole('tab', { name: 'Audit log' }).click()
await page.getByRole('list', { name: 'Events' }).getByText(new RegExp(`${bob.name} was denied`)).first().waitFor()
await shot('12-audit-log-denied')
await page.getByRole('link', { name: 'Account activity' }).first().click()
await page.getByRole('heading', { name: 'Account activity' }).waitFor()
await page.getByRole('list', { name: 'Events' }).getByText('Alice Owner signed in').first().waitFor()
await page.getByRole('list', { name: 'Events' }).getByText(`Failed sign-in attempt for ${alice.email}`).waitFor()
await shot('13-account-activity')
await page.goto(`${BASE}/my-tasks`)
await page.getByRole('tab', { name: 'All my projects' }).click()
await page.getByRole('link', { name: 'Write homepage copy' }).first().click()
await page.waitForURL('**/tasks/*')
const deleteDisabled = await page.getByRole('button', { name: 'Delete' }).isDisabled()
if (!deleteDisabled) problems.push('owner can delete a Completed task in the UI')
await page.goBack()
await page.getByRole('tab', { name: 'All my projects' }).click()
await page.getByRole('cell', { name: /Write homepage copy/ }).waitFor()
await shot('08-my-tasks')
await page.getByRole('link', { name: 'Design new landing page' }).first().click()
await page.waitForURL('**/tasks/*')
await page.getByRole('button', { name: 'Delete' }).click()
await page.getByRole('dialog').getByRole('button', { name: 'Delete task' }).click()
await page.waitForURL('**/projects/*')
await toast('Task deleted')

step('mobile layout')
await page.setViewportSize({ width: 390, height: 844 })
await page.goto(`${BASE}/dashboard`)
await page.getByText('Recently updated tasks').waitFor()
await shot('09-mobile-dashboard')
for (const path of ['/dashboard', '/projects', '/my-tasks', projectPath]) {
  await page.goto(`${BASE}${path}`)
  await page.waitForLoadState('networkidle')
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 0) problems.push(`horizontal overflow of ${overflow}px on ${path} (mobile)`)
}
await page.goto(`${BASE}/dashboard`)
await page.getByRole('button', { name: 'Open navigation' }).click()
await page.getByRole('navigation', { name: 'Main navigation' }).last().waitFor()

await page.setViewportSize({ width: 1440, height: 900 })

step('theme: dark mode persists across reloads, system follows the OS')
const isDark = () => page.evaluate(() => document.documentElement.classList.contains('dark'))
const waitTheme = (dark) =>
  page.waitForFunction((expected) => document.documentElement.classList.contains('dark') === expected, dark)
await page.goto(`${BASE}/dashboard`)
await page.getByText('Recently updated tasks').waitFor()
await page.getByRole('radio', { name: 'Dark theme' }).click()
await waitTheme(true)
await shot('17-dashboard-dark')
await page.reload()
if (!(await isDark())) problems.push('dark mode did not persist after reload')
await page.goto(`${BASE}${projectPath}?view=board`)
await page.getByRole('region', { name: 'Todo column' }).waitFor()
await shot('18-board-dark')
await page.emulateMedia({ colorScheme: 'light' })
await page.getByRole('radio', { name: 'System theme' }).click()
await waitTheme(false)
await page.emulateMedia({ colorScheme: 'dark' })
await waitTheme(true)
await page.getByRole('radio', { name: 'Light theme' }).click()
await waitTheme(false)
await page.emulateMedia({ colorScheme: null })

step('an expired access token is silently refreshed and the user stays signed in')
await page.goto(`${BASE}/projects`)
await page.getByRole('heading', { name: 'Projects' }).first().waitFor()
const before = await page.evaluate(() => localStorage.getItem('arth_token'))
await page.evaluate(() => localStorage.setItem('arth_token', 'expired.access.token'))
await page.goto(`${BASE}/projects`)
await page.getByRole('link', { name: /^Website Redesign/ }).waitFor()
const after = await page.evaluate(() => localStorage.getItem('arth_token'))
if (after === 'expired.access.token' || after === before) problems.push('access token was not refreshed')
if (page.url().includes('/login')) problems.push('silent refresh bounced the user to /login')
await page.goto(`${BASE}/account/activity`)
await page.getByRole('list', { name: 'Events' }).getByText("Alice Owner's session was renewed").first().waitFor()

step('expired access token and no valid refresh token redirects to login')
await page.evaluate(() => {
  localStorage.setItem('arth_token', 'broken.token.value')
  localStorage.setItem('arth_refresh_token', 'broken-refresh-token-value')
})
await page.goto(`${BASE}/projects`)
await page.waitForURL('**/login')

step('Swagger documentation')
await page.goto(`${BASE}/docs`)
await page.locator('.swagger-ui .opblock').first().waitFor({ timeout: 30000 })
await page.screenshot({ path: `${SHOTS}/10-swagger-docs.png` })

await browser.close()

if (problems.length) {
  console.error('\nPROBLEMS:\n' + problems.join('\n'))
  process.exit(1)
}
console.log('\nE2E workflow passed')
