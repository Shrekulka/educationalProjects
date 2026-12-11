from dbm import sqlite3

import discord
from discord.ext import commands
import os, sqlite3

intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print("Бот 'Смотритель' успешно запущен")

    global base,cur
    base = sqlite3.connect("discord_db")
    cur = base.cursor()
    if base:
        print("DataBase connected ... OK")

@bot.command()
async def test(ctx):
    await ctx.send('грязно выругался...')

@bot.command()
async def info(ctx, arg=None):
    author = ctx.message.author
    if arg == None:
        await ctx.send(f"{author} Введите:\n!info common")

bot.run(os.getenv('TOKEN'))