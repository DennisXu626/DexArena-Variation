"""Record CPU contacts at every physics step of a frozen registered trial."""

import argparse
import gzip
import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np

import single_chain as chain
from cpu_rng import isolate_cpu_rng
from shape_checked_chain import checked_factory


ROOT = Path(__file__).resolve().parent
MARKERS = (
    'success', 'bolt_place_candidate', 'bolt_place_distance', 'bolt_upright',
    'bolt_on_table', 'bolt_settled', 'bolt_released', 'nut_on_bolt',
    'nut_seat_distance', 'nut_grasped',
)


def contact_factory(factory, stages):
    def create(registration, backend, slots):
        gym = factory(registration, backend, slots)
        env = gym.unwrapped
        stage = registration.removeprefix('NutBolt').removesuffix('-Sharpa-v1')
        substep = env._after_simulation_step
        step = gym.step
        steps = []
        hits = []
        entities = {}
        substep_number = 0
        stages[stage] = dict(frames=steps, contact_points=hits)

        def capture_contacts():
            nonlocal substep_number
            result = substep()
            substep_number += 1
            if not entities:
                entities.update({link._bodies[0].entity: link.name for link in env.agent.robot.get_links()})
                entities[env.bolt._bodies[0].entity] = 'bolt'
                if env.has_nut:
                    entities[env.nut._bodies[0].entity] = 'free_nut'
                    entities.update({link._bodies[0].entity: 'assembly/' + link.name
                                     for link in env.nut_revolute.get_links()})
                if env.has_platform:
                    entities[env.platform._bodies[0].entity] = 'platform'
            target = 'bolt' if stage == 'PickBolt' else 'free_nut'
            stages[stage]['physics_timestep_s'] = env.scene.px.timestep
            for contact in env.scene.get_contacts():
                names = [entities.get(body.entity, body.entity.name) for body in contact.bodies]
                if target not in names:
                    continue
                for point in contact.points:
                    impulse = float(np.linalg.norm(point.impulse))
                    if impulse > 1e-7:
                        hits.append([len(steps) + 1, substep_number, *names, impulse,
                                     *map(float, point.position)])
            return result

        def capture_step(action):
            nonlocal substep_number
            substep_number = 0
            result = step(action)
            info = result[-1]
            steps.append(dict(
                step=len(steps) + 1, substeps=substep_number,
                measurements={key: info[key][0].item() for key in MARKERS if key in info},
                bolt_pose=env.bolt.pose.raw_pose[0].cpu().tolist(),
                free_nut_pose=env.nut.pose.raw_pose[0].cpu().tolist() if env.has_nut else None,
                robot_qpos=env.agent.robot.qpos[0].cpu().tolist(),
            ))
            return result

        env._after_simulation_step = capture_contacts
        gym.step = capture_step
        return gym
    return create


def summarize(stage, record):
    target = 'bolt' if stage == 'PickBolt' else 'free_nut'
    partners = defaultdict(lambda: dict(frames=set(), peak_point_impulse_Ns=0.0, sum_impulse_Ns=0.0))
    for frame, _, a, b, impulse, *_ in record['contact_points']:
        partner = partners[b if a == target else a]
        partner['frames'].add(frame)
        partner['peak_point_impulse_Ns'] = max(partner['peak_point_impulse_Ns'], impulse)
        partner['sum_impulse_Ns'] += impulse
    for partner in partners.values():
        frames = partner.pop('frames')
        partner.update(first_frame=min(frames), last_frame=max(frames), frames_with_contact=len(frames))
    return partners


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edge', choices=('nut-right-p161', 'nut-right-p176', 'nut-right-p181', 'bolt-bottom-m566', 'bolt-top-p1014','bolt-right-m184'))
    parser.add_argument('case')
    parser.add_argument('seed', type=int, choices=(717, 1917))
    parser.add_argument('--matched-interior-tape', action='store_true')
    parser.add_argument('--output-root', type=Path,
                        help='write the instrumented CPU run under an existing evidence root')
    coordinates = parser.add_mutually_exclusive_group()
    coordinates.add_argument('--controlled-nut-x-mm', type=int, choices=(161, 176, 181))
    coordinates.add_argument('--controlled-bolt-y-mm', type=int, choices=(-566, -571, -576))
    args = parser.parse_args()
    if args.output_root is not None and (args.matched_interior_tape or
                                         args.controlled_nut_x_mm is not None or
                                         args.controlled_bolt_y_mm is not None):
        parser.error('--output-root cannot be combined with controlled-coordinate evidence modes')
    edge = ROOT / 'inward' / args.edge
    output = args.output_root if args.output_root is not None else edge / 'contact-recheck'
    source_root = edge / 'sources'
    if args.matched_interior_tape:
        source_root = edge / 'matched-interior-tape'
        output = edge / 'matched-interior-results'
    if args.controlled_nut_x_mm is not None:
        output = edge / 'contact-x-control' / str(args.controlled_nut_x_mm)
    if args.controlled_bolt_y_mm is not None:
        output = edge / 'contact-y-control' / str(args.controlled_bolt_y_mm)
    run = output / args.case / 'shared' / f'cpu-{args.seed}'
    report = run / 'contacts.json'
    if report.is_file():
        print(report, flush=True)
        return
    if (run / 'summary.json').is_file():
        raise RuntimeError(f'Existing trace without a contact receipt: {run}')
    os.environ['NUT_SHORT_SOURCES'] = str(source_root)
    isolate_cpu_rng()
    stages, shapes = {}, []
    original_make, original_source = chain.make, chain.source

    def controlled_source(case):
        tape, layout, prior = original_source(case)
        if args.controlled_nut_x_mm is not None:
            layout['nut'][0] = args.controlled_nut_x_mm / 1000
        if args.controlled_bolt_y_mm is not None:
            layout['bolt'][1] = args.controlled_bolt_y_mm / 1000
        return tape, layout, prior

    chain.make = contact_factory(checked_factory(original_make, shapes), stages)
    chain.source = controlled_source
    try:
        chain.formal(args.case, 'shared', 'cpu', args.seed, output)
    finally:
        chain.make, chain.source = original_make, original_source

    tape_path, layout, prior = controlled_source(args.case)
    receipt = chain.read(run / 'summary.json')
    assert receipt['frozen_source_sha256'] == chain.n.sha(tape_path)
    for stage, record in stages.items():
        archive = run / (stage + '.npz')
        assert receipt['stages'][stage]['archive_sha256'] == chain.n.sha(archive)
        with np.load(archive, allow_pickle=False) as data:
            pose = np.asarray([frame['bolt_pose'] for frame in record['frames']])
            np.testing.assert_array_equal(pose, data['bolt'][:, 0])
            if 'free_nut' in data:
                pose = np.asarray([frame['free_nut_pose'] for frame in record['frames']])
                np.testing.assert_array_equal(pose, data['free_nut'][:, 0])
    shape_receipt = dict(evidence=shapes, passed=bool(shapes),
        summary_sha256=chain.n.sha(run / 'summary.json'),
        left_source=chain.n.sha(ROOT / 'single-left-contact-shapes.json'),
        right_source=chain.n.sha(ROOT.parent / 'review/nut_stress/contact-skin.json'))
    assert shapes and shape_receipt['summary_sha256'] == chain.n.sha(run / 'summary.json')
    (run / 'cooked-shapes.json').write_text(json.dumps(shape_receipt, indent=2), encoding='utf-8')
    raw = run / 'contacts-by-substep.json.gz'
    with gzip.open(raw, 'wt', encoding='utf-8') as stream:
        json.dump(stages, stream, separators=(',', ':'))
    report.write_text(json.dumps(dict(
        case=args.case, seed=args.seed, backend='physx_cpu', layout=layout,
        frozen_source_sha256=chain.n.sha(tape_path), expected_source_steps=prior,
        stage_summary_sha256=chain.n.sha(run / 'summary.json'), contacts_sha256=chain.n.sha(raw),
        instrument_sha256=chain.n.sha(Path(__file__)),
        contact_columns=['frame', 'substep', 'body_a', 'body_b', 'impulse_Ns', 'x_m', 'y_m', 'z_m'],
        native_events={stage: entry['first_native'] for stage, entry in receipt['stages'].items()},
        cooked_shapes=shapes, contact_partners={stage: summarize(stage, row) for stage, row in stages.items()},
    ), indent=2), encoding='utf-8')
    print(report, flush=True)


if __name__ == '__main__':
    main()
