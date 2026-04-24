"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                  PHONE TRACKING & CALL LOGS MODULE                          ║
╚══════════════════════════════════════════════════════════════════════════════╝
PRIVATE USE ONLY
"""

import discord
from discord.ext import commands
from datetime import datetime
import phonenumbers
from phonenumbers import geocoder, carrier, timezone
import aiosqlite

class PhoneTracker(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        async with aiosqlite.connect("data/security.db") as db:
            await db.executescript("""
                CREATE TABLE IF NOT EXISTS phone_numbers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone_number TEXT UNIQUE NOT NULL,
                    location TEXT,
                    carrier TEXT,
                    timezone TEXT,
                    country_code TEXT,
                    last_checked REAL DEFAULT 0,
                    added_at REAL DEFAULT (strftime('%s','now'))
                );

                CREATE TABLE IF NOT EXISTS call_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone_id INTEGER NOT NULL,
                    call_type TEXT NOT NULL,
                    contact_name TEXT,
                    contact_number TEXT,
                    timestamp REAL NOT NULL,
                    duration INTEGER DEFAULT 0,
                    notes TEXT
                );
            """)
            await db.commit()
        self.bot.logger.info("✅ Phone database tables initialized")

    @commands.group(name="phone", invoke_without_command=True)
    @commands.is_owner()
    async def phone_group(self, ctx):
        embed = discord.Embed(title="📱 Phone Tracking System", color=0x2f3136)
        embed.add_field(name="Commands", value="""
`!phone track <number>` - Get location details
`!phone logs <number>` - View call history
`!phone addlog <number> <type> <contact> <duration>` - Add call log
`!phone list` - List tracked numbers
        """)
        await ctx.send(embed=embed)

    @phone_group.command(name="track")
    @commands.is_owner()
    async def track_phone(self, ctx, *, phone_number: str):
        try:
            parsed = phonenumbers.parse(phone_number, None)
            if not phonenumbers.is_valid_number(parsed):
                return await ctx.reply("❌ Invalid phone number")

            location = geocoder.description_for_number(parsed, "en")
            carrier_name = carrier.name_for_number(parsed, "en")
            tz = timezone.time_zones_for_number(parsed)
            country = phonenumbers.region_code_for_number(parsed)
            international = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)

            async with aiosqlite.connect("data/security.db") as db:
                await db.execute("""
                    INSERT OR REPLACE INTO phone_numbers
                    (phone_number, location, carrier, timezone, country_code, last_checked)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (phone_number, location, carrier_name, tz[0] if tz else "Unknown", country, datetime.utcnow().timestamp()))
                await db.commit()

            embed = discord.Embed(title="📱 Phone Location Report", color=0x00ff00, timestamp=datetime.utcnow())
            embed.add_field(name="📞 Number", value=international, inline=False)
            embed.add_field(name="📍 Location", value=f"{location}\nCountry: {country}\nTimezone: {tz[0] if tz else 'Unknown'}", inline=False)
            embed.add_field(name="📡 Carrier", value=carrier_name if carrier_name else "Unknown", inline=False)
            await ctx.send(embed=embed)

        except Exception as e:
            await ctx.reply(f"⚠️ Error: {str(e)}")

    @phone_group.command(name="logs")
    @commands.is_owner()
    async def view_logs(self, ctx, *, phone_number: str):
        async with aiosqlite.connect("data/security.db") as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT id FROM phone_numbers WHERE phone_number = ?", (phone_number,))
            phone = await cursor.fetchone()
            if not phone:
                return await ctx.reply("❌ Number not tracked")

            cursor = await db.execute("SELECT * FROM call_logs WHERE phone_id = ? ORDER BY timestamp DESC LIMIT 30", (phone['id'],))
            logs = await cursor.fetchall()

        embed = discord.Embed(title=f"📞 Call Logs • {phone_number}", color=0x3498db)
        if not logs:
            embed.description = "⚠️ No call logs found"
            return await ctx.send(embed=embed)

        incoming = outgoing = missed = 0
        total_time = 0
        output = ""

        for log in logs:
            time = datetime.fromtimestamp(log['timestamp']).strftime("%d/%m %H:%M")
            duration = f"{log['duration']//60}m {log['duration']%60}s"
            if log['call_type'] == "INCOMING":
                icon = "📥"
                incoming +=1
            elif log['call_type'] == "OUTGOING":
                icon = "📤"
                outgoing +=1
            else:
                icon = "❌"
                missed +=1
            total_time += log['duration']
            output += f"{icon} {time} | `{log['contact_name']}` | {duration}\n"

        embed.add_field(name="📊 Summary", value=f"📥 {incoming} | 📤 {outgoing} | ❌ {missed}\nTotal: {total_time//60} min")
        embed.add_field(name="📋 History", value=output[:1024], inline=False)
        await ctx.send(embed=embed)

    @phone_group.command(name="addlog")
    @commands.is_owner()
    async def add_log(self, ctx, phone_number: str, call_type: str, contact: str, duration: int):
        call_type = call_type.upper()
        if call_type not in ["INCOMING", "OUTGOING", "MISSED"]:
            return await ctx.reply("❌ Use INCOMING / OUTGOING / MISSED")

        async with aiosqlite.connect("data/security.db") as db:
            cursor = await db.execute("SELECT id FROM phone_numbers WHERE phone_number = ?", (phone_number,))
            phone = await cursor.fetchone()
            if not phone:
                return await ctx.reply("❌ Track number first with !phone track")

            await db.execute("""
                INSERT INTO call_logs (phone_id, call_type, contact_name, contact_number, timestamp, duration)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (phone[0], call_type, contact, phone_number, datetime.utcnow().timestamp(), duration))
            await db.commit()

        await ctx.reply("✅ Call log added")

    @phone_group.command(name="list")
    @commands.is_owner()
    async def list_numbers(self, ctx):
        async with aiosqlite.connect("data/security.db") as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM phone_numbers ORDER BY added_at DESC")
            numbers = await cursor.fetchall()

        embed = discord.Embed(title="📱 Tracked Numbers", color=0x9b59b6)
        for num in numbers:
            embed.add_field(name=num['phone_number'], value=f"📍 {num['location']}\n📡 {num['carrier']}", inline=False)
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(PhoneTracker(bot))