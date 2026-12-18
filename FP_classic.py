from pygame import *
from random import randint
from sys import exit
from os import path, chdir

# картинки шукаємо в тій самій папці, де лежить гра
chdir(path.dirname(path.abspath(__file__)))

init()

window_size = 1200, 800
window = display.set_mode(window_size)
clock = time.Clock()

GROUND = 735  # висота землі на фоні


def load_bird(filename):
    """Завантажує пташку та прибирає картатий фон навколо неї."""
    img = image.load(filename).convert_alpha()
    w, h = img.get_size()
    stack = [(x, y) for x in range(w) for y in (0, h - 1)]
    stack += [(x, y) for y in range(h) for x in (0, w - 1)]
    while stack:
        x, y = stack.pop()
        if not (0 <= x < w and 0 <= y < h):
            continue
        red, green, blue, alpha = img.get_at((x, y))
        light = min(red, green, blue) >= 210
        gray = max(red, green, blue) - min(red, green, blue) < 20
        if alpha and light and gray:
            img.set_at((x, y), (0, 0, 0, 0))
            stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return img.subsurface(img.get_bounding_rect()).copy()


background = transform.scale(image.load("flappy bird.png").convert(), window_size)
bird_img = load_bird("Flappy.png")
bird_width = 90
bird_height = bird_width * bird_img.get_height() // bird_img.get_width()
bird_img = transform.scale(bird_img, (bird_width, bird_height))

player_rect = Rect(150, window_size[1] // 2 - 100, bird_width, bird_height)


def draw_pipe(rect):
    is_top = rect.top == 0
    cap = Rect(rect.x, rect.bottom - 40 if is_top else rect.top, rect.w, 40)
    body = rect.inflate(-12, 0)
    for part in (body, cap):
        draw.rect(window, (115, 191, 46), part)
        # відблиск ліворуч і тінь праворуч
        draw.rect(window, (156, 230, 89), (part.x + 12, part.y, 18, part.h))
        draw.rect(window, (85, 140, 34), (part.right - 28, part.y, 28, part.h))
        draw.rect(window, (50, 60, 40), part, 4)


def generate_pipes(count, pipe_width=140, gap=280, min_height=50,
                   max_height=400, distance=650, start_x=window_size[0]):
    pipes = []
    for i in range(count):
        height = randint(min_height, max_height)
        top_pipe = Rect(start_x, 0, pipe_width, height)
        bottom_pipe = Rect(start_x, height + gap, pipe_width,
                           GROUND - (height + gap))
        pipes.extend([top_pipe, bottom_pipe])
        start_x += distance
    return pipes


main_font = font.Font(None, 100)
small_font = font.Font(None, 50)

GRAVITY = 0.6
JUMP = -10
PIPE_SPEED = 6  # швидкість труб: більше число = швидше

# --- керування голосом ---
threshold = 0.04  # поріг гучності: менше число = чутливіший мікрофон
volume = 0.0


def hear(data, frames, time_info, status):
    """Викликається мікрофоном і запам'ятовує поточну гучність."""
    global volume
    volume = float((data ** 2).mean() ** 0.5)


try:
    import sounddevice
    microphone = sounddevice.InputStream(channels=1, callback=hear)
    microphone.start()
except Exception as error:
    microphone = None
    print("Мікрофон недоступний:", error)


def load_record():
    try:
        with open("record.txt") as f:
            return int(f.read())
    except (OSError, ValueError):
        return 0


def draw_text(text, text_font, y):
    """Білий текст із чорною тінню по центру екрана."""
    for color, shift in (("black", 4), ("white", 0)):
        surface = text_font.render(text, True, color)
        window.blit(surface, surface.get_rect(center=(window_size[0] // 2 + shift, y + shift)))


def new_game():
    global pies, score, lose, started, velocity
    pies = generate_pipes(150)
    collected.clear()
    score = 0
    lose = False
    started = False
    velocity = 0
    player_rect.y = window_size[1] // 2 - 100


record = load_record()
collected = set()  # труби, біля яких монетку вже зібрано
paused = False
new_game()
running = True

while running:
    for e in event.get():
        if e.type == QUIT:
            running = False
        jump = (e.type == KEYDOWN and e.key in (K_SPACE, K_w)) or \
               (e.type == MOUSEBUTTONDOWN and e.button == 1)
        if e.type == KEYDOWN and e.key == K_p and started and not lose:
            paused = not paused
        if paused:
            continue
        if jump and not lose:
            started = True
            velocity = JUMP
        elif lose and (jump or (e.type == KEYDOWN and e.key == K_r)) \
                and player_rect.bottom >= GROUND:
            new_game()

        if e.type == KEYDOWN and e.key == K_UP:
            threshold = min(threshold + 0.005, 0.3)
        if e.type == KEYDOWN and e.key == K_DOWN:
            threshold = max(threshold - 0.005, 0.005)

    if paused:
        # екран завмирає, зверху лише напис
        draw_text("Пауза (P - продовжити)", small_font, 400)
        display.update()
        clock.tick(60)
        continue

    # поки ви говорите, пташка плавно набирає висоту
    if volume > threshold and not lose:
        started = True
        velocity = max(velocity - 1.5, -6)

    # що більше очок, то швидші труби
    speed = min(PIPE_SPEED + int(score) // 5, PIPE_SPEED * 2)

    if started:
        velocity = min(velocity + GRAVITY, 14)
        player_rect.y += round(velocity)
        if player_rect.top < 0:
            player_rect.top = 0
            velocity = 0

    window.blit(background, (0, 0))

    hitbox = player_rect.inflate(-14, -12)
    for pie in pies[:]:
        if started and not lose:
            pie.x -= speed
            if pie.right < player_rect.left <= pie.right + speed:
                score += 0.5
        draw_pipe(pie)

        # монетка є в кожному третьому (приблизно) проході: +2 очки
        if pie.top == 0 and pie.h % 3 == 0 and id(pie) not in collected:
            center = (pie.centerx, pie.bottom + (70 if pie.h % 2 else 210))
            coin = Rect(0, 0, 44, 44)
            coin.center = center
            if not lose and hitbox.colliderect(coin):
                collected.add(id(pie))
                score += 2
            else:
                draw.circle(window, "gold", center, 22)
                draw.circle(window, "orange", center, 22, 5)
                draw.rect(window, "orange", (center[0] - 3, center[1] - 11, 6, 22))

        if pie.right <= 0:
            collected.discard(id(pie))
            pies.remove(pie)
        elif hitbox.colliderect(pie):
            lose = True

    if len(pies) < 8:
        pies += generate_pipes(150, start_x=pies[-1].x + 650)

    if player_rect.bottom >= GROUND:
        player_rect.bottom = GROUND
        velocity = 0
        lose = True

    if lose and int(score) > record:
        record = int(score)
        try:
            with open("record.txt", "w") as f:
                f.write(str(record))
        except OSError:
            pass

    # пташка нахиляється вгору під час зльоту і вниз під час падіння
    angle = max(-70, min(25, -velocity * 4))
    rotated = transform.rotate(bird_img, angle)
    window.blit(rotated, rotated.get_rect(center=player_rect.center))

    draw_text(str(int(score)), main_font, 70)
    # шкала гучності: біла риска показує поріг
    if microphone:
        draw.rect(window, "black", (20, 20, 304, 24), 2)
        color = "red" if volume > threshold else "gray"
        draw.rect(window, color, (22, 22, min(int(volume * 1000), 300), 20))
        draw.rect(window, "white", (22 + int(threshold * 1000), 18, 4, 28))

    if not started:
        if microphone:
            draw_text("Стрілки вгору/вниз - чутливість", small_font, 610)
        else:
            draw_text("Мікрофон не знайдено", small_font, 610)
        draw_text("Говоріть, щоб злетіти (або пробіл)", small_font, 560)
    if lose:
        draw_text("Гру закінчено", main_font, 300)
        draw_text(f"Рекорд: {record}", small_font, 380)
        draw_text("Пробіл - грати знову", small_font, 440)

    display.update()
    clock.tick(60)

if microphone:
    microphone.stop()
quit()
exit()