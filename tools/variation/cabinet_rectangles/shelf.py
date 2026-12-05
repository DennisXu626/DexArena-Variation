"""Select a conditional shelf rectangle at the actual arm and cabinet pose."""
import numpy as np
import torch
from tasks.cabinet_pouring.cabinet_pouring_long import (
    BOTTLE_PLACE_TILT_COS, CAP_BOTTOM_MAX_Z, CabinetPouringLongEnv, link_piece_bounds,
)

from .reach import RightArmReach, separated
from .regions import SPEC, UnavailableLayout, largest_grid_rectangle


def collision_boxes(links):
    pieces = [link_piece_bounds(link) for link in links]
    return np.concatenate([piece for piece in pieces if piece.size])


class ScreenedShelf:
    _layout_yaw_used = True
    close_at_start = False

    def _cache_bottle_geometry(self):
        super()._cache_bottle_geometry()
        body = self._collision_vertices_local(self.source)
        cap = self._cap_collision_vertices_local.cpu().numpy() + [0., 0., self.cap_mount_z]
        verts = np.vstack((body, cap))
        r = np.linalg.norm(verts[:, :2], axis=1).max()
        self.bottle_box = np.array([[-r, -r, verts[:, 2].min()], [r, r, verts[:, 2].max()]])
        tilt = np.sqrt(1 - BOTTLE_PLACE_TILT_COS**2)
        self.bottle_envelope = (self.place_radius - self._source_bottom_support_radius
                                + r + np.max(abs(self.bottle_box[:, 2])) * tilt)
        cap_outer = np.linalg.norm(self._collision_vertices_local(self.cap_twin), axis=1).max()
        self.cap_envelope = self.cap_place_radius + cap_outer
        self.cap_rest_top = CAP_BOTTOM_MAX_Z + 2 * cap_outer
        self.arm_reach = None

    def _shelf_bottle_xyz(self, b, cabinet_xy_offset, layout=None):
        return super()._shelf_bottle_xyz(b, cabinet_xy_offset, self.shelf_layout)

    def _shelf_point(self, arm, base_inverse):
        root = self.cabinet.pose.sp
        transform = root.to_transformation_matrix().astype(float)
        links = self._cabinets[0].links_map
        body = link_piece_bounds(links["link_1"], relative_to=root)
        door = links["link_0"]
        obstacles = np.concatenate([body, link_piece_bounds(door, relative_to=root)])
        low_boxes = obstacles[obstacles[:, 0, 2] + root.p[2] <= self.cap_rest_top]
        for xy, radius, boxes in ((self.place_center_xy, self.bottle_envelope, obstacles),
                                  (self.cap_place_center_xy, self.cap_envelope, low_boxes)):
            center = transform[:2, :2].T @ (np.array(xy) - root.p[:2])
            gap = np.maximum(np.maximum(boxes[:, 0, :2] - center, center - boxes[:, 1, :2]), 0.)
            if np.any(np.linalg.norm(gap, axis=1) <= radius):
                raise UnavailableLayout("Open cabinet overlaps a tabletop placement zone.")

        closed_door = None
        if self.close_at_start:
            self.cabinet.set_qpos(self.cabinet.get_qlimits()[:, :, 0].clone())
            self.cabinet.set_qvel(torch.zeros_like(self.cabinet.qpos))
            if not separated(arm, link_piece_bounds(door)):
                raise UnavailableLayout("Closed door intersects the initial arm.")
            closed_door = link_piece_bounds(door, relative_to=root)

        top = self.shelf_ceiling_z - root.p[2]
        sizes = body[:, 1] - body[:, 0]
        panel, = body[(abs(body[:, 1, 2] - top) < .0001) & (sizes[:, 0] > .2)
                      & (sizes[:, 1] > .2) & (sizes[:, 2] < .03)]
        front = panel[0, 0]
        mouth = front - .065
        bottom_margin = self._source_bottom_support_radius + .0001
        base_from_cabinet = base_inverse @ transform

        def reachable(depth_cm, lateral_cm):
            pos = np.array([front + depth_cm / 100, lateral_cm / 100, top - self.source_z_lo + .001])
            if np.any(pos[:2] < panel[0, :2] + bottom_margin) or np.any(pos[:2] > panel[1, :2] - bottom_margin):
                return False
            world = transform[:3, :3] @ pos + transform[:3, 3]
            if not separated(self.bottle_box[None] + world, arm):
                return False
            if closed_door is not None and not separated(self.bottle_box[None] + pos, closed_door):
                return False
            sweep = self.bottle_box + pos
            sweep[0, 0] = mouth + self.bottle_box[0, 0]
            sweep[1, 2] += .015
            return (separated(sweep[None], obstacles) and
                    self.arm_reach.path(base_from_cabinet, obstacles, pos + [0, 0, .01], mouth))

        grid = SPEC["shelf"]
        step = grid["grid_cm"]
        def axis(name):
            low, high = grid[name]
            return np.arange(low, high + step / 2, step)
        depths, lateral = axis("depth_cm"), axis("lateral_cm")
        passed = np.array([[reachable(x, y) for y in lateral] for x in depths])
        bounds = largest_grid_rectangle(passed, depths, lateral)
        if bounds is None:
            raise UnavailableLayout("No positive-area screened shelf rectangle at this cabinet pose.")
        for _ in range(1 if "shelf_uv" in self.rectangle_request else 32):
            uv = self.draw_uv("shelf_uv")
            point = bounds[0] + uv * (bounds[1] - bounds[0])
            if reachable(*point):
                self.layout_report.update(shelf_uv=uv.tolist(), shelf_bounds_cm=bounds.tolist(),
                                          shelf_depth_lateral_cm=point.tolist())
                return np.array([front + point[0] / 100, point[1] / 100])
        raise UnavailableLayout(f"Requested shelf point failed the extraction path at {point.tolist()} cm.")

    def _initialize_cabinet(self, env_idx, b, door_open=False, layout=None):
        robot = self.agent.robot
        if self.arm_reach is None:
            self.arm_reach = RightArmReach(self)
        arm = collision_boxes(robot.get_links())
        base_inverse = np.linalg.inv(robot.pose.sp.to_transformation_matrix().astype(float))
        explicit = self.rectangle_request.keys() & {"cabinet_uv", "shelf_uv", "yaw_deg"}
        reason = "No cabinet that clears the arm."
        for _ in range(1 if explicit else 48):
            xy, yaw = self.draw_cabinet()
            self.shelf_layout = np.array([[*xy, yaw, 0., 0.]], dtype=np.float32)
            offset = CabinetPouringLongEnv._initialize_cabinet(self, env_idx, b, True, self.shelf_layout)
            if not separated(arm, collision_boxes(self._cabinets[0].get_links())):
                reason = "Open cabinet intersects the initial arm."
                continue
            try:
                local = self._shelf_point(arm, base_inverse)
            except UnavailableLayout as exc:
                reason = str(exc)
                continue
            self.shelf_layout[0, 3:] = local
            return offset
        raise UnavailableLayout(f"{reason} Requested {self.rectangle_request}, cabinet XY {xy}, yaw {yaw:g}.")
