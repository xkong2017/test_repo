import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from robot import Robot

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# One robot instance per channel
robots: dict[int, Robot] = {}


def get_robot(channel_id: int) -> Robot:
    if channel_id not in robots:
        robots[channel_id] = Robot()
    return robots[channel_id]


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")


@bot.command(name="CREATE")
async def cmd_create(ctx):
    """Create the robot at (0, 0) facing North."""
    robot = get_robot(ctx.channel.id)
    await ctx.send(robot.create())


@bot.command(name="MOVE")
async def cmd_move(ctx):
    """Move the robot one step forward."""
    robot = get_robot(ctx.channel.id)
    await ctx.send(robot.move())


@bot.command(name="LEFT")
async def cmd_left(ctx):
    """Turn the robot left (counter-clockwise)."""
    robot = get_robot(ctx.channel.id)
    await ctx.send(robot.turn_left())


@bot.command(name="RIGHT")
async def cmd_right(ctx):
    """Turn the robot right (clockwise)."""
    robot = get_robot(ctx.channel.id)
    await ctx.send(robot.turn_right())


@bot.command(name="REPORT")
async def cmd_report(ctx):
    """Report the robot's current position and direction."""
    robot = get_robot(ctx.channel.id)
    await ctx.send(robot.report())


@bot.command(name="RESET")
async def cmd_reset(ctx):
    """Reset the robot for this channel."""
    robots[ctx.channel.id] = Robot()
    await ctx.send("Robot reset.")


@bot.command(name="HELP_ROBOT")
async def cmd_help_robot(ctx):
    """Show available robot commands."""
    help_text = (
        "**Robot Simulator Commands**\n"
        "`!CREATE` — Place robot at (0,0) facing North\n"
        "`!MOVE` — Move one step forward\n"
        "`!LEFT` — Turn left (counter-clockwise)\n"
        "`!RIGHT` — Turn right (clockwise)\n"
        "`!REPORT` — Print current position and direction (e.g. `0 1 W`)\n"
        "`!RESET` — Reset the robot\n\n"
        "Grid: 10×10, origin at bottom-left corner."
    )
    await ctx.send(help_text)


if __name__ == "__main__":
    if not TOKEN:
        raise ValueError("DISCORD_TOKEN is not set. Copy .env.example to .env and add your token.")
    bot.run(TOKEN)
