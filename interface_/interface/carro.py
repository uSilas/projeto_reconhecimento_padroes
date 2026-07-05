import pygame
from pygame.locals import *
from sys import exit
from pathlib import Path
import requests
import math

pygame.init()

# -----------------------------
# CONFIG
# -----------------------------

LARGURA = 1566
ALTURA = 880

tela = pygame.display.set_mode((LARGURA, ALTURA))
pygame.display.set_caption("Projeto Voz")

BASE_DIR = Path(__file__).resolve().parent

SPRITE_LADO_PATH = BASE_DIR / "Porsche_julio" / "Porsche_lado.png"
SPRITE_CIMA_PATH = BASE_DIR / "Porsche_julio" / "Porsche_cima.png"
FUNDO_PATH = BASE_DIR / "fundo.png"

# -----------------------------
# API
# -----------------------------

def get_command():
    try:
        res = requests.get("http://localhost:8001/command", timeout=0.05)
        return res.json().get("command")
    except:
        return None

# -----------------------------
# CARRO
# -----------------------------

class Carro(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()

        # sprites base
        self.sprite_lado = pygame.image.load(SPRITE_LADO_PATH).convert_alpha()
        self.sprite_cima = pygame.image.load(SPRITE_CIMA_PATH).convert_alpha()

        self.sprite_lado = pygame.transform.scale(self.sprite_lado, (240, 120))
        self.sprite_cima = pygame.transform.scale(self.sprite_cima, (80, 160))

        self.image = self.sprite_lado
        self.rect = self.image.get_rect(center=(LARGURA // 2, ALTURA // 2))

        self.velocidade = 2
        self.angulo = 0
        self.andando = False

    # -----------------------------
    # DIREÇÃO CARDINAL
    # -----------------------------

    def get_direcao_cardinal(self):
        ang = (self.angulo + 45) % 360

        if ang < 90:
            return "direita"
        elif ang < 180:
            return "cima"
        elif ang < 270:
            return "esquerda"
        else:
            return "baixo"

    # -----------------------------
    # COMANDOS
    # -----------------------------

    def executar_comando(self, comando: str):
        if comando == "pare":
            self.andando = False

        elif comando == "siga":
            self.andando = True

        elif comando == "esquerda":
            self.angulo += 90
            self.andando = True
            self.atualizar_imagem()

        elif comando == "direita":
            self.angulo -= 90
            self.andando = True
            self.atualizar_imagem()

        elif comando == "voltar":
            self.angulo += 180
            self.andando = True
            self.atualizar_imagem()

    # -----------------------------
    # ATUALIZA IMAGEM
    # -----------------------------

    def atualizar_imagem(self):
        direcao = self.get_direcao_cardinal()
        centro = self.rect.center

        if direcao == "direita":
            self.image = self.sprite_lado

        elif direcao == "esquerda":
            self.image = pygame.transform.flip(self.sprite_lado, True, False)

        elif direcao == "cima":
            self.image = self.sprite_cima

        elif direcao == "baixo":
            self.image = pygame.transform.flip(self.sprite_cima, False, True)

        self.rect = self.image.get_rect(center=centro)

    # -----------------------------
    # UPDATE
    # -----------------------------

    def update(self):
        if self.andando:
            rad = math.radians(-self.angulo)
            dx = math.cos(rad) * self.velocidade
            dy = math.sin(rad) * self.velocidade

            self.rect.x += dx
            self.rect.y += dy

        # limites da tela
        self.rect.left = max(self.rect.left, 0)
        self.rect.right = min(self.rect.right, LARGURA)
        self.rect.top = max(self.rect.top, 0)
        self.rect.bottom = min(self.rect.bottom, ALTURA)

# -----------------------------
# TEXTO UI
# -----------------------------

class TextoCommandPrint:
    def __init__(self, posicao=(50, 50)):
        self.green = (0, 255, 0)
        self.font = pygame.font.Font('freesansbold.ttf', 32)

        self.texto_atual = "Aguardando comando..."
        self.surface = self.font.render(self.texto_atual, True, self.green)

        self.rect = self.surface.get_rect()
        self.rect.topleft = posicao

    def atualizar_texto(self, novo_texto: str):
        self.texto_atual = f'comando: {novo_texto}'
        self.surface = self.font.render(self.texto_atual, True, self.green)

    def desenhar(self, tela):
        tela.blit(self.surface, self.rect)

# -----------------------------
# INIT
# -----------------------------

carro = Carro()
grupo = pygame.sprite.Group(carro)

clock = pygame.time.Clock()

imagem_fundo = pygame.image.load(FUNDO_PATH).convert()
imagem_fundo = pygame.transform.scale(imagem_fundo, (LARGURA, ALTURA))

texto_ui = TextoCommandPrint((20, 20))

# -----------------------------
# LOOP PRINCIPAL
# -----------------------------

while True:
    clock.tick(60)

    for event in pygame.event.get():
        if event.type == QUIT:
            pygame.quit()
            exit()

        # debug teclado
        if event.type == KEYDOWN:
            if event.key == K_a:
                carro.executar_comando("esquerda")
            elif event.key == K_d:
                carro.executar_comando("direita")
            elif event.key == K_s:
                carro.executar_comando("voltar")
            elif event.key == K_w:
                carro.executar_comando("siga")
            elif event.key == K_SPACE:
                carro.executar_comando("pare")

    # API
    comando = get_command()

    if comando:
        comando = comando.strip().lower()
        print("Comando recebido:", comando)

        carro.executar_comando(comando)
        texto_ui.atualizar_texto(comando)

    tela.blit(imagem_fundo, (0, 0))

    grupo.update()
    grupo.draw(tela)
    texto_ui.desenhar(tela)

    pygame.display.flip()