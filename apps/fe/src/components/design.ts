import { actionButton } from '@seed-design/css/recipes/action-button'
import { badge } from '@seed-design/css/recipes/badge'
import { listItem } from '@seed-design/css/recipes/list-item'

export const primaryAction = actionButton({ variant: 'brandSolid', size: 'medium' }) + ' survey-button survey-primary-action'
export const secondaryAction = actionButton({ variant: 'neutralOutline', size: 'medium' }) + ' survey-button survey-outline-action'
export const compactAction = actionButton({ variant: 'neutralWeak', size: 'medium' }) + ' survey-button survey-weak-action'
export const compactOutlineAction = actionButton({ variant: 'neutralOutline', size: 'medium' }) + ' survey-button survey-outline-action'
export const destructiveAction = actionButton({ variant: 'criticalSolid', size: 'medium' }) + ' survey-button survey-destructive-action'
export const segment = 'survey-segment'
export const rowSlots = listItem()
export const neutralBadge = badge({ tone: 'neutral', variant: 'weak', size: 'medium' })
export const positiveBadge = badge({ tone: 'positive', variant: 'weak', size: 'medium' })
export const warningBadge = badge({ tone: 'warning', variant: 'weak', size: 'medium' })
