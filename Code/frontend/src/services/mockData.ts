// Fictional demo data for the browser preview. Names and organisation are invented.
// The only real entry is the team's own Unity prototype; its content is a draft and is labelled as such.
import type {
  AuditEntry,
  Me,
  Organisation,
  ProcedureSummary,
  SessionDetail,
  SessionEvent,
  SimulationDetail,
  User,
} from './types';
import { DEMO_SIMULATIONS } from './demoSimulations';

export const ORGANISATION: Organisation = { id: 'org-demo', name: 'Example Training Institute (demo)' };

export const USERS: User[] = [
  { id: 'u-1', name: 'Alex Morgan', email: 'alex.morgan@example.org', roles: ['trainee'], status: 'active', lastActiveAt: '2026-11-17T15:42:00Z' },
  { id: 'u-2', name: 'Sam Rivera', email: 'sam.rivera@example.org', roles: ['instructor'], status: 'active', lastActiveAt: '2026-11-16T09:10:00Z' },
  { id: 'u-3', name: 'Jordan Ellis', email: 'jordan.ellis@example.org', roles: ['content_manager'], status: 'active', lastActiveAt: '2026-11-15T11:25:00Z' },
  { id: 'u-4', name: 'Riley Park', email: 'riley.park@example.org', roles: ['org_admin', 'instructor'], status: 'active', lastActiveAt: '2026-11-18T08:02:00Z' },
  { id: 'u-5', name: 'Casey Lund', email: 'casey.lund@example.org', roles: ['trainee'], status: 'suspended', lastActiveAt: '2026-09-30T13:00:00Z' },
];

export function asMe(u: User): Me {
  return { ...u, organisation: ORGANISATION };
}

const ENDO_ID = 'endo-access-canal-prep';

// Mirrors the shape of GET /simulations/{id} versions[].procedure. Step, instrument and error names are
// deliberately placeholders: the real ones come from Simulations/packages/endo.root-canal-access/procedure.json once it is
// written and reviewed (medical-accuracy-guard: never invent procedure steps).
const ROOT_CANAL_PROCEDURE: ProcedureSummary = {
  title: 'Root canal: access and canal preparation (mock placeholder)',
  validationStatus: 'draft',
  disclaimer: 'Mock preview data. Not clinically reviewed; does not assess clinical competence.',
  steps: [1, 2, 3].map((n) => ({
    id: `step-${n}`,
    title: `Step ${n} (placeholder)`,
    goal: 'Defined by the package procedure.json once published.',
  })),
  instruments: [{ id: 'instrument-1', name: 'Instrument (placeholder)' }],
  metrics: [{ id: 'elapsed', name: 'Elapsed time', unit: 's' }],
  errors: [{ id: 'error-1', name: 'Error event (placeholder)' }],
};
const MB = 1024 * 1024;

export const SIMULATIONS: SimulationDetail[] = [
  {
    id: 'endo.root-canal-access',
    title: 'Root canal: access and canal preparation (draft)',
    description:
      'Step-by-step practice of access cavity and canal preparation on a single tooth model. Draft content: not clinically reviewed.',
    anatomicalRegion: 'Oral cavity / tooth',
    procedureCategory: 'Endodontics',
    trainingLevel: null,
    compatibility: ['desktop'],
    availability: 'available',
    latestVersion: '0.1.0',
    validation: { status: 'draft', notes: 'Not clinically reviewed.' },
    estimatedMinutes: null,
    coverage: ['Procedure steps from the package procedure.json'],
    hardware: ['desktop', 'AR (phone)'],
    interactionModes: ['Mouse and keyboard', 'AR (phone)'],
    limitations: [
      'Draft: not clinically reviewed.',
      'Rigid models only; no tissue mechanics.',
      'Metrics are descriptive and do not assess clinical competence.',
    ],
    assets: [],
    versions: [
      { version: '0.1.0', releasedAt: '2026-12-03T00:00:00Z', minRuntime: '0.1.0', sizeBytes: 0, validation: { status: 'draft' }, changelog: 'Mock entry; the real version comes from the package pipeline.', procedure: ROOT_CANAL_PROCEDURE },
    ],
    procedure: ROOT_CANAL_PROCEDURE,
  },
  {
    id: ENDO_ID,
    title: 'Endodontic access and canal preparation',
    description:
      'Desktop prototype of a root canal procedure workflow: access and canal preparation steps on a simplified tooth model, with a simulated radiograph view.',
    anatomicalRegion: 'Dental',
    procedureCategory: 'Root canal (endodontics)',
    trainingLevel: 'intermediate',
    compatibility: ['desktop'],
    availability: 'available',
    latestVersion: '0.1.0',
    validation: { status: 'draft', notes: 'Team prototype. Not reviewed by clinicians.' },
    estimatedMinutes: 20,
    coverage: [
      'Access step on a simplified tooth model (prototype geometry)',
      'Canal preparation step (prototype geometry)',
      'Simulated radiograph view',
      'Procedure event recording for session review',
    ],
    hardware: ['Windows 10 or 11 desktop', 'Dedicated GPU recommended', 'Mouse and keyboard'],
    interactionModes: ['Desktop: mouse and keyboard'],
    limitations: [
      'Draft content: not reviewed by clinicians.',
      'Tooth geometry is simplified and is not anatomically validated.',
      'No haptic feedback; instrument forces are not simulated.',
      'Intended for familiarisation with the workflow only. It does not assess or establish clinical competence.',
    ],
    assets: [
      { path: 'models/tooth.glb', kind: 'model', sizeBytes: 18 * MB },
      { path: 'models/instruments.glb', kind: 'model', sizeBytes: 9 * MB },
      { path: 'textures/radiograph.png', kind: 'texture', sizeBytes: 4 * MB },
      { path: 'config/scenario.json', kind: 'config', sizeBytes: 12 * 1024 },
    ],
    versions: [
      {
        version: '0.1.0',
        releasedAt: '2026-11-10T00:00:00Z',
        minRuntime: '0.1.0',
        sizeBytes: 31 * MB,
        validation: { status: 'draft', notes: 'Team prototype. Not reviewed by clinicians.' },
        changelog: 'First packaged prototype.',
      },
    ],
  },
  {
    id: 'placeholder-a',
    title: 'Placeholder simulation A (placeholder)',
    description: 'Placeholder entry used to exercise the catalogue layout. No content exists.',
    anatomicalRegion: 'Placeholder region A',
    procedureCategory: 'Placeholder category',
    trainingLevel: 'foundation',
    compatibility: ['desktop', 'tablet'],
    availability: 'restricted',
    latestVersion: '0.0.1',
    validation: { status: 'internal-review' },
    estimatedMinutes: null,
    coverage: ['Placeholder: no content'],
    hardware: ['Not specified'],
    interactionModes: ['Not specified'],
    limitations: ['Placeholder entry. There is no simulation content behind it.'],
    assets: [],
    versions: [
      { version: '0.0.1', releasedAt: '2026-10-01T00:00:00Z', minRuntime: '0.1.0', sizeBytes: 0, validation: { status: 'internal-review' }, changelog: 'Placeholder.' },
    ],
  },
  {
    id: 'placeholder-b',
    title: 'Placeholder simulation B (placeholder)',
    description: 'Placeholder entry used to exercise the catalogue layout. No content exists.',
    anatomicalRegion: 'Placeholder region B',
    procedureCategory: 'Placeholder category',
    trainingLevel: 'advanced',
    compatibility: ['headset'],
    availability: 'unavailable',
    latestVersion: '0.0.1',
    validation: { status: 'draft' },
    estimatedMinutes: null,
    coverage: ['Placeholder: no content'],
    hardware: ['Not specified'],
    interactionModes: ['Not specified'],
    limitations: ['Placeholder entry. There is no simulation content behind it.'],
    assets: [],
    versions: [
      { version: '0.0.1', releasedAt: '2026-09-15T00:00:00Z', minRuntime: '0.1.0', sizeBytes: 0, validation: { status: 'draft' }, changelog: 'Placeholder.' },
    ],
  },
  ...DEMO_SIMULATIONS, // five Blender demo packages (Simulations/packages/<id>), generated by Code/tools/gen_demo_catalogue.py
];

/** Neutral workflow events (no clinical measurements). */
export function demoEvents(endAt: number, ending: 'completed' | 'aborted' | 'interrupted'): SessionEvent[] {
  const ev: SessionEvent[] = [
    { seq: 1, t: 0, name: 'scene_loaded', data: { scene: 'endo-prototype' } },
    { seq: 2, t: 4_000, name: 'step_started', data: { step: 'access' } },
    { seq: 3, t: Math.round(endAt * 0.45), name: 'step_completed', data: { step: 'access' } },
    { seq: 4, t: Math.round(endAt * 0.5), name: 'step_started', data: { step: 'canal_preparation' } },
    { seq: 5, t: Math.round(endAt * 0.6), name: 'paused', data: {} },
    { seq: 6, t: Math.round(endAt * 0.62), name: 'resumed', data: {} },
  ];
  if (ending === 'completed') ev.push({ seq: 7, t: endAt - 1_000, name: 'step_completed', data: { step: 'canal_preparation' } });
  if (ending === 'interrupted') ev.push({ seq: 7, t: endAt, name: 'checkpoint', data: { note: 'last checkpoint before the runtime stopped' } });
  return ev.filter((e) => e.t <= endAt);
}

function session(
  id: string,
  userId: string,
  startedAt: string,
  durationMs: number | null,
  status: SessionDetail['status'],
): SessionDetail & { userId: string } {
  const start = Date.parse(startedAt);
  const ending = status === 'completed' || status === 'aborted' || status === 'interrupted' ? status : 'aborted';
  return {
    id,
    userId,
    simulationId: ENDO_ID,
    simulationTitle: 'Endodontic access and canal preparation',
    version: '0.1.0',
    device: 'desktop',
    status,
    startedAt,
    endedAt: durationMs === null ? null : new Date(start + durationMs).toISOString(),
    durationMs,
    events: durationMs === null ? [] : demoEvents(durationMs, ending),
    eventCount: 0, // mockApi reports events.length
    summary: status === 'completed' ? { stepsCompleted: 2, stepsTotal: 2 } : null,
    replaySupported: false,
  };
}

export const SESSIONS: (SessionDetail & { userId: string })[] = [
  session('s-1007', 'u-1', '2026-11-17T15:10:00Z', 1_260_000, 'completed'),
  session('s-1006', 'u-1', '2026-11-16T10:02:00Z', 540_000, 'interrupted'),
  session('s-1005', 'u-1', '2026-11-14T13:30:00Z', 180_000, 'aborted'),
  session('s-1004', 'u-1', '2026-11-12T09:00:00Z', 1_410_000, 'completed'),
  session('s-1003', 'u-4', '2026-11-11T16:20:00Z', 900_000, 'completed'),
  session('s-1002', 'u-2', '2026-11-10T14:00:00Z', 1_020_000, 'completed'),
];

export const AUDIT: AuditEntry[] = [
  { id: 'a-9', at: '2026-11-18T08:02:11Z', actor: 'Riley Park', action: 'auth.login', target: 'Riley Park' },
  { id: 'a-8', at: '2026-11-17T15:31:04Z', actor: 'Alex Morgan', action: 'session.end', target: 's-1007 (completed)' },
  { id: 'a-7', at: '2026-11-16T10:11:40Z', actor: 'system', action: 'session.interrupted', target: 's-1006' },
  { id: 'a-6', at: '2026-11-15T11:25:00Z', actor: 'Jordan Ellis', action: 'content.version_published', target: 'endo-access-canal-prep 0.1.0 (draft)' },
  { id: 'a-5', at: '2026-10-01T09:00:00Z', actor: 'Riley Park', action: 'user.suspended', target: 'Casey Lund' },
];
