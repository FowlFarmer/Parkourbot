from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import pygame

from control import Action
from sim import ParkourEnv


ROOT = Path(__file__).resolve().parents[1]
WOOL_TEXTURE = ROOT / "assets" / "textures" / "wool.png"
SKYBOX_TEXTURE = ROOT / "assets" / "textures" / "skybox.png"
SKY = (135, 190, 235)
REACH_DISTANCE = 5.0
BLOCK_COLORS = {
    "red_wool": (190, 46, 46),
    "default": (190, 70, 70),
}


@dataclass
class Camera:
    width: int
    height: int
    fov_deg: float = 80.0

    @property
    def focal(self) -> float:
        return (self.width / 2.0) / math.tan(math.radians(self.fov_deg) / 2.0)


class PygameViewer:
    def __init__(
        self,
        env: ParkourEnv,
        width: int = 960,
        height: int = 540,
        fov_deg: float = 100.0,
        fullscreen: bool = True,
        target_fps: int = 120,
    ):
        self.env = env
        self.base_fov_deg = fov_deg
        self.camera = Camera(width, height, fov_deg=fov_deg)
        self.fullscreen = fullscreen
        self.target_fps = target_fps
        self.mouse_sensitivity = 0.12
        self.clock = pygame.time.Clock()
        self.font: pygame.font.Font | None = None
        self.block_texture: pygame.Surface | None = None
        self.skybox_texture: pygame.Surface | None = None
        self.block_base_color = BLOCK_COLORS["red_wool"]
        self.keys_down: set[int] = set()
        self.prev_sim_pos = self.env.player.pos
        self.curr_sim_pos = self.env.player.pos
        self.render_pos = self.env.player.pos
        self.sky_render_size = (320, 180)

    def run(self, max_frames: int | None = None) -> None:
        pygame.init()
        pygame.display.set_caption("Parkourbot Sim")
        flags = pygame.FULLSCREEN if self.fullscreen else 0
        screen = pygame.display.set_mode((self.camera.width, self.camera.height), flags)
        if self.fullscreen:
            self.camera.width, self.camera.height = screen.get_size()
        pygame.event.set_grab(True)
        if hasattr(pygame.mouse, "set_relative_mode"):
            pygame.mouse.set_relative_mode(True)
        pygame.mouse.set_visible(False)
        mouse_center = (self.camera.width // 2, self.camera.height // 2)
        pygame.mouse.set_pos(mouse_center)
        pygame.mouse.get_rel()
        self.font = pygame.font.SysFont("Menlo", 16)
        self.block_texture = self._load_texture(WOOL_TEXTURE)
        self.skybox_texture = self._load_texture(SKYBOX_TEXTURE)
        self.block_base_color = BLOCK_COLORS["red_wool"]

        running = True
        frames = 0
        accumulator = 0.0
        last_time = pygame.time.get_ticks() / 1000.0

        while running:
            now = pygame.time.get_ticks() / 1000.0
            accumulator += now - last_time
            last_time = now
            mouse_dx = 0
            mouse_dy = 0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    self.keys_down.add(event.key)
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_BACKSPACE:
                        self.env.reset()
                        self.prev_sim_pos = self.env.player.pos
                        self.curr_sim_pos = self.env.player.pos
                        self.render_pos = self.env.player.pos
                elif event.type == pygame.KEYUP:
                    self.keys_down.discard(event.key)
                elif event.type == pygame.MOUSEMOTION:
                    mouse_dx += event.rel[0]
                    mouse_dy += event.rel[1]

            mouse_x, mouse_y = pygame.mouse.get_pos()
            center_dx = mouse_x - mouse_center[0]
            center_dy = mouse_y - mouse_center[1]
            if center_dx or center_dy:
                pygame.mouse.set_pos(mouse_center)
            if not mouse_dx and not mouse_dy:
                mouse_dx = center_dx
                mouse_dy = center_dy
            self.env.apply_look_delta(
                yaw_delta=-mouse_dx * self.mouse_sensitivity,
                pitch_delta=mouse_dy * self.mouse_sensitivity,
            )

            while accumulator >= 1.0 / 20.0:
                keys = pygame.key.get_pressed()
                mods = pygame.key.get_mods()
                sprinting = self._key_down(keys, pygame.K_r)
                sneaking = (
                    self._key_down(keys, pygame.K_LSHIFT)
                    or self._key_down(keys, pygame.K_RSHIFT)
                    or self._key_down(keys, pygame.K_c)
                    or bool(mods & pygame.KMOD_SHIFT)
                )
                action = Action(
                    forward=self._key_down(keys, pygame.K_w),
                    back=self._key_down(keys, pygame.K_s),
                    left=self._key_down(keys, pygame.K_a),
                    right=self._key_down(keys, pygame.K_d),
                    jump=self._key_down(keys, pygame.K_SPACE),
                    sprint=sprinting and not sneaking,
                    sneak=sneaking,
                )
                self._update_dynamic_fov(action)
                self.prev_sim_pos = self.env.player.pos
                self.env.step(action)
                self.curr_sim_pos = self.env.player.pos
                accumulator -= 1.0 / 20.0

            alpha = max(0.0, min(1.0, accumulator / (1.0 / 20.0)))
            self.render_pos = self._lerp3(self.prev_sim_pos, self.curr_sim_pos, alpha)
            self.draw(screen)
            pygame.display.flip()
            frames += 1
            if max_frames is not None and frames >= max_frames:
                running = False
            self.clock.tick(self.target_fps)

        pygame.quit()

    def _key_down(self, pressed: pygame.key.ScancodeWrapper, key: int) -> bool:
        return bool(pressed[key] or key in self.keys_down)

    def draw(self, screen: pygame.Surface) -> None:
        self._draw_skybox(screen)

        faces = []
        for pos, block_type in self.env.map.blocks.items():
            faces.extend(
                self._project_block(pos, BLOCK_COLORS.get(block_type, BLOCK_COLORS["default"]))
            )

        for depth, points, color in sorted(faces, key=lambda item: item[0], reverse=True):
            if len(points) >= 3:
                pygame.draw.polygon(screen, color, points)

        selected_block = self._raycast_block()
        if selected_block is not None:
            self._draw_block_outline(screen, selected_block)

        cx = self.camera.width // 2
        cy = self.camera.height // 2
        pygame.draw.line(screen, (245, 245, 245), (cx - 7, cy), (cx + 7, cy), 1)
        pygame.draw.line(screen, (245, 245, 245), (cx, cy - 7), (cx, cy + 7), 1)
        pygame.draw.line(screen, (20, 20, 20), (cx - 3, cy), (cx + 3, cy), 1)
        pygame.draw.line(screen, (20, 20, 20), (cx, cy - 3), (cx, cy + 3), 1)
        self._draw_hud(screen)

    def _project_block(self, pos: tuple[int, int, int], color: tuple[int, int, int]) -> list:
        x, y, z = pos
        corners = [
            (x, y, z),
            (x + 1, y, z),
            (x + 1, y + 1, z),
            (x, y + 1, z),
            (x, y, z + 1),
            (x + 1, y, z + 1),
            (x + 1, y + 1, z + 1),
            (x, y + 1, z + 1),
        ]
        projected = [self._project_point(corner) for corner in corners]
        face_indices = [
            (0, 1, 2, 3),
            (5, 4, 7, 6),
            (4, 0, 3, 7),
            (1, 5, 6, 2),
            (3, 2, 6, 7),
            (4, 5, 1, 0),
        ]
        faces = []
        for indices in face_indices:
            if self.block_texture is not None:
                faces.extend(self._textured_face(corners, indices, color))
                continue

            pts = [projected[i] for i in indices]
            if any(p is None for p in pts):
                continue
            points = [(p[0], p[1]) for p in pts if p is not None]
            depth = sum(p[2] for p in pts if p is not None) / len(pts)
            shade = max(0.45, min(1.0, 1.0 - depth * 0.025))
            base = self.block_base_color if self.block_texture is not None else color
            shaded = tuple(max(0, min(255, int(c * shade))) for c in base)
            faces.append((depth, points, shaded))
        return faces

    def _textured_face(
        self,
        corners: list[tuple[float, float, float]],
        indices: tuple[int, int, int, int],
        tint: tuple[int, int, int],
    ) -> list:
        if self.block_texture is None:
            return []

        a, b, c, d = [corners[i] for i in indices]
        tiles = 6
        tex_w, tex_h = self.block_texture.get_size()
        faces = []
        for u_i in range(tiles):
            u0 = u_i / tiles
            u1 = (u_i + 1) / tiles
            for v_i in range(tiles):
                v0 = v_i / tiles
                v1 = (v_i + 1) / tiles
                projected = [
                    self._project_point(self._face_point(a, b, c, d, u0, v0)),
                    self._project_point(self._face_point(a, b, c, d, u1, v0)),
                    self._project_point(self._face_point(a, b, c, d, u1, v1)),
                    self._project_point(self._face_point(a, b, c, d, u0, v1)),
                ]
                if any(point is None for point in projected):
                    continue
                sample_x = min(tex_w - 1, int(((u0 + u1) * 0.5) * tex_w))
                sample_y = min(tex_h - 1, int(((v0 + v1) * 0.5) * tex_h))
                sample = self.block_texture.get_at((sample_x, sample_y))
                luminance = (sample.r + sample.g + sample.b) / (3.0 * 255.0)
                color = tuple(
                    max(0, min(255, int(channel * (0.55 + 0.45 * luminance))))
                    for channel in tint
                )
                depth = sum(point[2] for point in projected if point is not None) / 4.0
                shade = max(0.45, min(1.0, 1.0 - depth * 0.025))
                shaded = tuple(max(0, min(255, int(channel * shade))) for channel in color)
                points = [(point[0], point[1]) for point in projected if point is not None]
                faces.append((depth, points, shaded))
        return faces

    def _face_point(
        self,
        a: tuple[float, float, float],
        b: tuple[float, float, float],
        c: tuple[float, float, float],
        d: tuple[float, float, float],
        u: float,
        v: float,
    ) -> tuple[float, float, float]:
        top = self._lerp3(a, b, u)
        bottom = self._lerp3(d, c, u)
        return self._lerp3(top, bottom, v)

    def _lerp3(
        self,
        a: tuple[float, float, float],
        b: tuple[float, float, float],
        t: float,
    ) -> tuple[float, float, float]:
        return (
            a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t,
        )

    def _project_point(self, point: tuple[float, float, float]) -> tuple[int, int, float] | None:
        px, py, pz = self._render_eye()
        x = point[0] - px
        y = point[1] - py
        z = point[2] - pz

        yaw = math.radians(self.env.player.yaw)
        pitch = math.radians(self.env.player.pitch)

        cos_y = math.cos(-yaw)
        sin_y = math.sin(-yaw)
        xz = x * cos_y - z * sin_y
        zz = x * sin_y + z * cos_y

        cos_p = math.cos(pitch)
        sin_p = math.sin(pitch)
        yz = y * cos_p + zz * sin_p
        depth = -y * sin_p + zz * cos_p

        if depth <= 0.05:
            return None

        sx = int(self.camera.width / 2 + xz * self.camera.focal / depth)
        sy = int(self.camera.height / 2 - yz * self.camera.focal / depth)
        margin = 2000
        if sx < -margin or sx > self.camera.width + margin or sy < -margin or sy > self.camera.height + margin:
            return None
        return (sx, sy, depth)

    def _draw_skybox(self, screen: pygame.Surface) -> None:
        if self.skybox_texture is None:
            screen.fill(SKY)
            return

        tex_w, tex_h = self.skybox_texture.get_size()
        sky_w = min(self.sky_render_size[0], self.camera.width)
        sky_h = min(self.sky_render_size[1], self.camera.height)
        sky_view = pygame.Surface((sky_w, sky_h))

        yaw = math.radians(self.env.player.yaw)
        pitch = math.radians(self.env.player.pitch)
        cos_y = math.cos(yaw)
        sin_y = math.sin(yaw)
        cos_p = math.cos(pitch)
        sin_p = math.sin(pitch)
        tan_half_fov = math.tan(math.radians(max(1.0, min(179.0, self.camera.fov_deg))) / 2.0)
        aspect = self.camera.height / self.camera.width

        sky_view.lock()
        for sy in range(sky_h):
            cam_y = -(2.0 * ((sy + 0.5) / sky_h) - 1.0) * tan_half_fov * aspect
            for sx in range(sky_w):
                cam_x = (2.0 * ((sx + 0.5) / sky_w) - 1.0) * tan_half_fov
                cam_z = 1.0

                world_y = cam_y * cos_p - cam_z * sin_p
                yaw_plane_z = cam_y * sin_p + cam_z * cos_p
                world_x = cam_x * cos_y - yaw_plane_z * sin_y
                world_z = cam_x * sin_y + yaw_plane_z * cos_y
                length = math.sqrt(world_x * world_x + world_y * world_y + world_z * world_z)
                world_x /= length
                world_y /= length
                world_z /= length

                longitude = math.atan2(-world_x, world_z)
                latitude = math.asin(max(-1.0, min(1.0, world_y)))
                tex_x = int(((longitude / (2.0 * math.pi)) % 1.0) * tex_w) % tex_w
                tex_y = int((0.5 - latitude / math.pi) * (tex_h - 1))
                sky_view.set_at((sx, sy), self.skybox_texture.get_at((tex_x, tex_y)))
        sky_view.unlock()

        sky = pygame.transform.smoothscale(sky_view, (self.camera.width, self.camera.height))
        screen.blit(sky, (0, 0))

    def _raycast_block(self) -> tuple[int, int, int] | None:
        x, y, z = self._render_eye()
        yaw = math.radians(self.env.player.yaw)
        pitch = math.radians(self.env.player.pitch)
        cos_pitch = math.cos(pitch)
        direction = (
            -math.sin(yaw) * cos_pitch,
            -math.sin(pitch),
            math.cos(yaw) * cos_pitch,
        )

        step = 0.025
        distance = 0.0
        while distance <= REACH_DISTANCE:
            sample = (
                x + direction[0] * distance,
                y + direction[1] * distance,
                z + direction[2] * distance,
            )
            block = (
                math.floor(sample[0]),
                math.floor(sample[1]),
                math.floor(sample[2]),
            )
            if block in self.env.map.blocks:
                return block
            distance += step
        return None

    def _render_eye(self) -> tuple[float, float, float]:
        eye_offset = self.env.player.eye[1] - self.env.player.y
        return (
            self.render_pos[0],
            self.render_pos[1] + eye_offset,
            self.render_pos[2],
        )

    def _draw_block_outline(self, screen: pygame.Surface, pos: tuple[int, int, int]) -> None:
        x, y, z = pos
        corners = [
            (x, y, z),
            (x + 1, y, z),
            (x + 1, y + 1, z),
            (x, y + 1, z),
            (x, y, z + 1),
            (x + 1, y, z + 1),
            (x + 1, y + 1, z + 1),
            (x, y + 1, z + 1),
        ]
        projected = [self._project_point(corner) for corner in corners]
        edges = [
            (0, 1),
            (1, 2),
            (2, 3),
            (3, 0),
            (4, 5),
            (5, 6),
            (6, 7),
            (7, 4),
            (0, 4),
            (1, 5),
            (2, 6),
            (3, 7),
        ]
        for a, b in edges:
            if projected[a] is None or projected[b] is None:
                continue
            start = (projected[a][0], projected[a][1])
            end = (projected[b][0], projected[b][1])
            pygame.draw.line(screen, (20, 20, 20), start, end, 3)
            pygame.draw.line(screen, (245, 245, 245), start, end, 1)

    def _draw_hud(self, screen: pygame.Surface) -> None:
        if self.font is None:
            return
        obs = self.env.observation()
        lines = [
            f"{obs['map_name']}  tick={obs['tick']}",
            f"pos=({obs['pos'][0]:.2f}, {obs['pos'][1]:.2f}, {obs['pos'][2]:.2f})",
            f"vel=({obs['vel'][0]:.2f}, {obs['vel'][1]:.2f}, {obs['vel'][2]:.2f}) ground={obs['on_ground']} sneak={obs['sneaking']}",
            "WASD move | Space jump | R sprint | Shift/C sneak | Backspace reset | Esc quit",
        ]
        y = 8
        for line in lines:
            surf = self.font.render(line, True, (10, 10, 10))
            screen.blit(surf, (8, y))
            y += 20

    def _load_texture(self, path: Path) -> pygame.Surface | None:
        if not path.exists():
            return None
        return pygame.image.load(path).convert_alpha()

    def _update_dynamic_fov(self, action: Action) -> None:
        # Vanilla-style dynamic FOV: sprinting is commonly measured as roughly
        # a 10% FOV increase before interpolation/settings modifiers.
        target = self.base_fov_deg * 1.10 if action.sprint else self.base_fov_deg
        self.camera.fov_deg += (target - self.camera.fov_deg) * 0.35

    def _average_texture_color(self, texture: pygame.Surface | None) -> tuple[int, int, int] | None:
        if texture is None:
            return None
        width, height = texture.get_size()
        total = [0, 0, 0]
        count = width * height
        for x in range(width):
            for y in range(height):
                color = texture.get_at((x, y))
                total[0] += color.r
                total[1] += color.g
                total[2] += color.b
        return (total[0] // count, total[1] // count, total[2] // count)
