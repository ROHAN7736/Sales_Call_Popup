from channels.generic.websocket import AsyncJsonWebsocketConsumer


class CallConsumer(AsyncJsonWebsocketConsumer):
    group = "sales"

    async def connect(self):
        user = self.scope["user"]
        if not (user.is_authenticated and user.is_staff):
            await self.close()
            return
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def call_incoming(self, event):
        await self.send_json(event["popup"])
