from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from perlin_noise import PerlinNoise
import random
from math import floor

# =================================================================
# 1. ИНИЦИАЛИЗАЦИЯ ПРИЛОЖЕНИЯ (ВСЕГДА ПЕРВАЯ СТРОКА)
# =================================================================
# Установим лимит FPS для отладки, но после оптимизации он должен быть 60+
window.title = 'Voxel World (Optimized with Textures)'
app = Ursina()
window.borderless = False
window.exit_button.visible = False

# =================================================================
# 2. ОПРЕДЕЛЕНИЯ КЛАССОВ И ФУНКЦИЙ
# =================================================================

# --- ИМЕНА ВАШИХ ТЕКСТУР ---
# Ursina ищет файлы с этими именами в папке 'textures/'
GRASS_TEXTURE = 'grass'
STONE_TEXTURE = 'stone'
DIRT_TEXTURE = 'stone' # Временное использование stone.png для грязи, так как у нас нет отдельного dirt.png

CHUNK_SIZE = 16
CHUNK_HEIGHT = 256 

# Словари для хранения данных
world_blocks = {} 
chunks = {}

# Инициализация генератора шума
noise = PerlinNoise(octaves=1, seed=random.randint(10000, 99999)) 


# --- НОВЫЙ КЛАСС ДЛЯ ЧАНКА (ОДИН МЕШ ДЛЯ МНОЖЕСТВА БЛОКОВ) ---
class Chunk(Entity):
    # Применяем текстуру grass.png по умолчанию, но будем менять UV в зависимости от грани
    def __init__(self, position=(0, 0, 0)):
        super().__init__(
            parent=scene,
            position=position,
            model=None, # Модель будет создана динамически
            # Используем одну текстуру. В идеале это должен быть атлас.
            # Пока что ВСЕ блоки в чанке используют эту текстуру
            texture=GRASS_TEXTURE, 
            color=color.white,
            collider='mesh' 
        )
        self.chunk_x = int(position[0] / CHUNK_SIZE)
        self.chunk_z = int(position[2] / CHUNK_SIZE)
        self.generate_mesh()

    def generate_mesh(self):
        vertices = []
        triangles = []
        uvs = [] # UV-координаты 
        colors = [] # Добавляем цвета для различения блоков
        
        blocks_data = self.get_blocks_in_chunk()
        
        # Итерируемся по всем возможным позициям в чанке
        for x in range(CHUNK_SIZE):
            for z in range(CHUNK_SIZE):
                for y in range(CHUNK_HEIGHT):
                    pos = (x, y, z)
                    block_type = blocks_data.get(pos) # None, 'grass', 'stone'

                    if block_type is not None:
                        
                        # Определяем цвет и тип блока
                        block_material = block_type 
                        
                        # Временное назначение цвета для визуализации разных блоков
                        if block_material == 'grass':
                            block_color = color.green
                        elif block_material == 'stone':
                            block_color = color.gray
                        else:
                            block_color = color.white

                        # Добавляем геометрию куба только для видимых граней (базовая окклюзия)
                        if self.is_face_visible(blocks_data, x, y, z, 'right'):
                            self.add_face_data(x, y, z, 'right', vertices, triangles, uvs, colors, block_color, block_material)
                        if self.is_face_visible(blocks_data, x, y, z, 'left'):
                            self.add_face_data(x, y, z, 'left', vertices, triangles, uvs, colors, block_color, block_material)
                        if self.is_face_visible(blocks_data, x, y, z, 'top'):
                            self.add_face_data(x, y, z, 'top', vertices, triangles, uvs, colors, block_color, block_material)
                        if self.is_face_visible(blocks_data, x, y, z, 'bottom'):
                            self.add_face_data(x, y, z, 'bottom', vertices, triangles, uvs, colors, block_color, block_material)
                        if self.is_face_visible(blocks_data, x, y, z, 'front'):
                            self.add_face_data(x, y, z, 'front', vertices, triangles, uvs, colors, block_color, block_material)
                        if self.is_face_visible(blocks_data, x, y, z, 'back'):
                            self.add_face_data(x, y, z, 'back', vertices, triangles, uvs, colors, block_color, block_material)
                        

        # Создаем и назначаем новый меш
        self.model = Mesh(
            vertices=vertices, 
            triangles=triangles, 
            uvs=uvs, 
            colors=colors, # Передаем массив цветов
            mode='triangle'
        )
        
        # ЯВНО ГЕНЕРИРУЕМ НОРМАЛИ для исправления проблем с освещением/нормалями
        self.model.generate_normals()
        
        self.collider = 'mesh' # Обновляем коллайдер

    # Очень простая окклюзия (проверяет, есть ли сосед)
    def is_face_visible(self, blocks_data, x, y, z, face):
        nx, ny, nz = x, y, z
        
        if face == 'right': nx += 1
        elif face == 'left': nx -= 1
        elif face == 'top': ny += 1
        elif face == 'bottom': ny -= 1
        elif face == 'front': nz += 1
        elif face == 'back': nz -= 1
            
        # Если позиция находится за пределами чанка (пока игнорируем соседей)
        if nx < 0 or nx >= CHUNK_SIZE or nz < 0 or nz >= CHUNK_SIZE or ny < 0 or ny >= CHUNK_HEIGHT:
            return True # Грань на краю чанка всегда видима
        
        # Если соседний блок пуст - грань видима
        return blocks_data.get((nx, ny, nz)) is None

    # Добавляет данные о гранях в меш
    def add_face_data(self, x, y, z, face, vertices, triangles, uvs, colors, block_color, block_material):
        v = len(vertices)
        
        # Базовая геометрия куба Ursina (ПРАВИЛЬНЫЙ ПОРЯДОК: обход против часовой стрелки, если смотреть снаружи)
        cube_vertices = {
            # Top: (x, y+0.5, z)
            'top': [(x-0.5, y+0.5, z+0.5), (x+0.5, y+0.5, z+0.5), (x+0.5, y+0.5, z-0.5), (x-0.5, y+0.5, z-0.5)],
            
            # Bottom: (x, y-0.5, z) - смотрим снизу вверх (обход CCW)
            'bottom': [(x-0.5, y-0.5, z-0.5), (x+0.5, y-0.5, z-0.5), (x+0.5, y-0.5, z+0.5), (x-0.5, y-0.5, z+0.5)],
            
            # Left (+X-): (x-0.5, y, z) - смотрим справа налево
            'left': [(x-0.5, y+0.5, z-0.5), (x-0.5, y-0.5, z-0.5), (x-0.5, y-0.5, z+0.5), (x-0.5, y+0.5, z+0.5)],
            
            # Right (+X+): (x+0.5, y, z) - смотрим слева направо
            'right': [(x+0.5, y+0.5, z+0.5), (x+0.5, y-0.5, z+0.5), (x+0.5, y-0.5, z-0.5), (x+0.5, y+0.5, z-0.5)],
            
            # Front (+Z+): (x, y, z+0.5) - смотрим сзади вперед
            'front': [(x-0.5, y+0.5, z+0.5), (x+0.5, y+0.5, z+0.5), (x+0.5, y-0.5, z+0.5), (x-0.5, y-0.5, z+0.5)],
            
            # Back (+Z-): (x, y, z-0.5) - смотрим спереди назад
            'back': [(x+0.5, y+0.5, z-0.5), (x-0.5, y+0.5, z-0.5), (x-0.5, y-0.5, z-0.5), (x+0.5, y-0.5, z-0.5)],
        }
        
        vertices.extend(cube_vertices[face])
        
        # Добавляем 2 треугольника
        # v+0, v+1, v+2 (Первый треугольник)
        # v+2, v+3, v+0 (Второй треугольник) - этот порядок гарантирует, что 
        # обход (и, следовательно, нормаль) будет согласованным.
        triangles.extend([(v+0, v+1, v+2), (v+2, v+3, v+0)])
        
        # --- ЛОГИКА ЦВЕТА (ВРЕМЕННОЕ РЕШЕНИЕ) ---
        # 4 вершины грани * 4 цвета
        colors.extend([block_color] * 4) 
        
        # --- ЛОГИКА UV-КООРДИНАТ ---
        
        # UV-координаты для растягивания текстуры на грань
        default_uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
        
        # В этой версии мы используем только UV по умолчанию, так как атлас отсутствует
        current_uvs = default_uv
        
        # Логика для разных текстур (для атласа) - пока игнорируется
        if block_material == 'grass':
            if face == 'top':
                # Это будет верхняя грань травы (GRASS_TEXTURE)
                pass 
            else:
                # Боковые и нижняя грань (должны быть DIRT_TEXTURE/STONE_TEXTURE)
                pass 
        elif block_material == 'stone':
             # Все грани камня (STONE_TEXTURE)
             pass
        
        uvs.extend(current_uvs)
        
        # NOTE: Вся логика, связанная с разными текстурами для одного блока, 
        # не работает без Texture Atlas. Сейчас все текстурируется как GRASS_TEXTURE.

    # Генерирует и кэширует данные о блоках для этого чанка
    def get_blocks_in_chunk(self):
        chunk_data = {}
        for x in range(CHUNK_SIZE):
            for z in range(CHUNK_SIZE):
                world_x = self.chunk_x * CHUNK_SIZE + x
                world_z = self.chunk_z * CHUNK_SIZE + z
                
                # Генерация высоты (аналог simplexNoise3D)
                height = noise([world_x * 0.05, world_z * 0.05]) * 20 + 30 
                height = floor(height) # Используем math.floor
                
                # Размещение верхнего блока (ТРАВА)
                chunk_data[(x, height, z)] = 'grass'
                
                # Размещение блоков под поверхностью (КАМЕНЬ)
                for y in range(height - 1, height - 6, -1): 
                    # Проверяем, что не выходим за нижнюю границу
                    if y >= 0:
                        chunk_data[(x, y, z)] = 'stone'
        return chunk_data


# --- ВОССТАНОВЛЕНИЕ ОСВЕЩЕНИЯ ---
AmbientLight(color=color.rgb(100, 100, 100)) 
DirectionalLight(direction=(1, -1, 1), color=color.rgb(150, 150, 150)) 


def generate_world():
    # Генерируем несколько чанков вокруг начала координат (0,0)
    CHUNK_VIEW_RANGE = 4 
    for cx in range(-CHUNK_VIEW_RANGE, CHUNK_VIEW_RANGE + 1):
        for cz in range(-CHUNK_VIEW_RANGE, CHUNK_VIEW_RANGE + 1):
            chunk_pos = (cx * CHUNK_SIZE, 0, cz * CHUNK_SIZE)
            # Создаем один объект Chunk для всего чанка
            new_chunk = Chunk(position=chunk_pos)
            chunks[(cx, cz)] = new_chunk


def input(key):
    # Логика разрушения/установки остается
    pass


# =================================================================
# 3. НАСТРОЙКА ИГРЫ (ОБЪЕКТЫ ИГРЫ)
# =================================================================

# Создание игрока
player = FirstPersonController(
    y=50, 
    gravity=0.5 
)

# Добавление перекрестия (крестик для прицеливания)
crosshair = Entity(
    parent=camera.ui, 
    model='quad', 
    color=color.pink, 
    scale=.005,
    rotation_z=45
)

# Генерируем мир
generate_world()

# =================================================================
# 4. ЗАПУСК ИГРЫ
# =================================================================
app.run()
