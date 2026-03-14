import asyncio
import random
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
import logging
import qrcode
from io import BytesIO

# Конфигурация
API_TOKEN = '7573659193:AAEZBWbp2g9RvLwHhimBrmwUwSGF-alN__s'  # Замените на ваш токен

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация бота и диспетчера
bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)
dp.middleware.setup(LoggingMiddleware())

# Состояния для FSM
class OrderState(StatesGroup):
    waiting_for_address = State()
    confirming_order = State()

# Данные о товарах (цены чуть ниже рыночных)
PRODUCTS = {
    'pod_systems': {
        'name': 'Под-системы',
        'description': 'Компактные устройства для парения с солевыми жидкостями',
        'items': {
            'vaporesso_xros': {
                'name': 'Vaporesso XROS 3',
                'description': 'Компактная под-система с регулировкой воздуха, аккумулятор 1000mAh',
                'price': 1890,
                'image': None
            },
            'uwell_caliburn': {
                'name': 'Uwell Caliburn G3',
                'description': 'Популярная под-система с сменными испарителями, 900mAh',
                'price': 1690,
                'image': None
            },
            'lost_vape_ursa': {
                'name': 'Lost Vape Ursa Nano 2',
                'description': 'Стильная под-система с контролем воздуха, 1000mAh',
                'price': 1990,
                'image': None
            },
            'oxva_xlim': {
                'name': 'OXVA Xlim Pro',
                'description': 'Под-система с большим экраном и регулировкой, 1000mAh',
                'price': 2090,
                'image': None
            }
        }
    },
    'e_liquids': {
        'name': 'Жидкости для электронных сигарет',
        'description': 'Солевые и обычные жидкости разных вкусов',
        'items': {
            'hs_salty': {
                'name': 'Husky Salty (солевая)',
                'description': 'Фруктовые и ягодные вкусы, 30ml, 20mg',
                'price': 390,
                'image': None
            },
            'puff_vi': {
                'name': 'Puff Vi (обычная)',
                'description': 'Классические и десертные вкусы, 60ml, 3mg',
                'price': 490,
                'image': None
            }
        }
    },
    'tobacco': {
        'name': 'Табачные изделия',
        'description': 'Сигареты, стики для IQOS и другие табачные изделия',
        'items': {
            'iqos_heets': {
                'name': 'IQOS HEETS (стики)',
                'description': 'Стики для систем нагревания табака, разные вкусы',
                'price': 290,
                'image': None
            },
            'parliament': {
                'name': 'Parliament Aqua Blue',
                'description': 'Классические сигареты, 20 шт',
                'price': 240,
                'image': None
            },
            'winston': {
                'name': 'Winston Xstyle',
                'description': 'Сигареты с ментоловой капсулой, 20 шт',
                'price': 210,
                'image': None
            }
        }
    }
}

# Хранилище адресов пользователей
user_addresses = {}

# Клавиатуры
def get_main_keyboard():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(KeyboardButton("🛍 Каталог"))
    keyboard.add(KeyboardButton("📦 Мои заказы"))
    keyboard.add(KeyboardButton("⚙️ Настройки"))
    keyboard.add(KeyboardButton("📞 Контакты"))
    return keyboard

def get_catalog_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=1)
    for category_id, category in PRODUCTS.items():
        keyboard.add(InlineKeyboardButton(
            f"{category['name']}", 
            callback_data=f"category_{category_id}"
        ))
    keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="back_to_main"))
    return keyboard

def get_category_keyboard(category_id):
    keyboard = InlineKeyboardMarkup(row_width=1)
    for item_id, item in PRODUCTS[category_id]['items'].items():
        keyboard.add(InlineKeyboardButton(
            f"{item['name']} - {item['price']}₽", 
            callback_data=f"item_{category_id}_{item_id}"
        ))
    keyboard.add(InlineKeyboardButton("🔙 Назад к категориям", callback_data="back_to_catalog"))
    return keyboard

def get_item_keyboard(category_id, item_id):
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(InlineKeyboardButton(
        "✅ Купить", 
        callback_data=f"buy_{category_id}_{item_id}"
    ))
    keyboard.add(InlineKeyboardButton(
        "🔙 Назад", 
        callback_data=f"category_{category_id}"
    ))
    return keyboard

def get_address_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(InlineKeyboardButton("📍 Отправить геолокацию", callback_data="send_location"))
    keyboard.add(InlineKeyboardButton("✏️ Ввести адрес вручную", callback_data="manual_address"))
    keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="back_to_settings"))
    return keyboard

def get_settings_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(InlineKeyboardButton("📍 Указать пункт выдачи", callback_data="set_pickup_point"))
    keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="back_to_main"))
    return keyboard

# Обработчики команд
@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    await message.answer(
        "👋 Добро пожаловать в магазин электронных сигарет и табачных изделий!\n\n"
        "У нас вы найдете:\n"
        "• Под-системы популярных брендов\n"
        "• Жидкости для электронных сигарет\n"
        "• Табачные изделия\n\n"
        "Выберите действие:",
        reply_markup=get_main_keyboard()
    )

@dp.message_handler(lambda message: message.text == "🛍 Каталог")
async def catalog(message: types.Message):
    await message.answer(
        "📋 Выберите категорию товаров:",
        reply_markup=get_catalog_keyboard()
    )

@dp.message_handler(lambda message: message.text == "⚙️ Настройки")
async def settings(message: types.Message):
    user_id = message.from_user.id
    address = user_addresses.get(user_id, "Не указан")
    
    await message.answer(
        f"⚙️ Настройки\n\n"
        f"📍 Ваш пункт выдачи: {address}\n\n"
        f"Выберите действие:",
        reply_markup=get_settings_keyboard()
    )

@dp.message_handler(lambda message: message.text == "📦 Мои заказы")
async def my_orders(message: types.Message):
    await message.answer(
        "📦 У вас пока нет заказов.\n"
        "Чтобы сделать заказ, перейдите в каталог."
    )

@dp.message_handler(lambda message: message.text == "📞 Контакты")
async def contacts(message: types.Message):
    await message.answer(
        "📞 Контакты:\n\n"
        "По всем вопросам: @support\n"
        "Телефон: +7 (999) 123-45-67\n"
        "Время работы: круглосуточно"
    )

# Обработчики callback-запросов
@dp.callback_query_handler(lambda c: c.data == 'back_to_main')
async def process_back_to_main(callback_query: types.CallbackQuery):
    await bot.answer_callback_query(callback_query.id)
    await bot.send_message(
        callback_query.from_user.id,
        "Главное меню:",
        reply_markup=get_main_keyboard()
    )

@dp.callback_query_handler(lambda c: c.data == 'back_to_catalog')
async def process_back_to_catalog(callback_query: types.CallbackQuery):
    await bot.answer_callback_query(callback_query.id)
    await bot.send_message(
        callback_query.from_user.id,
        "📋 Выберите категорию товаров:",
        reply_markup=get_catalog_keyboard()
    )

@dp.callback_query_handler(lambda c: c.data.startswith('category_'))
async def process_category(callback_query: types.CallbackQuery):
    category_id = callback_query.data.replace('category_', '')
    category = PRODUCTS.get(category_id)
    
    if category:
        await bot.answer_callback_query(callback_query.id)
        await bot.send_message(
            callback_query.from_user.id,
            f"📁 {category['name']}\n\n{category['description']}\n\nВыберите товар:",
            reply_markup=get_category_keyboard(category_id)
        )

@dp.callback_query_handler(lambda c: c.data.startswith('item_'))
async def process_item(callback_query: types.CallbackQuery):
    _, category_id, item_id = callback_query.data.split('_')
    category = PRODUCTS.get(category_id)
    item = category['items'].get(item_id)
    
    if item:
        await bot.answer_callback_query(callback_query.id)
        
        item_info = (
            f"📦 {item['name']}\n\n"
            f"{item['description']}\n\n"
            f"💰 Цена: {item['price']}₽\n\n"
            f"Выберите действие:"
        )
        
        await bot.send_message(
            callback_query.from_user.id,
            item_info,
            reply_markup=get_item_keyboard(category_id, item_id)
        )

@dp.callback_query_handler(lambda c: c.data.startswith('buy_'))
async def process_buy(callback_query: types.CallbackQuery, state: FSMContext):
    _, category_id, item_id = callback_query.data.split('_')
    user_id = callback_query.from_user.id
    
    # Проверяем, указан ли адрес
    if user_id not in user_addresses:
        await bot.answer_callback_query(callback_query.id, "Сначала укажите пункт выдачи в настройках!", show_alert=True)
        return
    
    await bot.answer_callback_query(callback_query.id)
    
    # Сохраняем информацию о товаре
    async with state.proxy() as data:
        data['category_id'] = category_id
        data['item_id'] = item_id
        data['item_name'] = PRODUCTS[category_id]['items'][item_id]['name']
        data['price'] = PRODUCTS[category_id]['items'][item_id]['price']
    
    # Генерируем случайную дату доставки (до 2 недель)
    delivery_days = random.randint(1, 14)
    delivery_date = datetime.now() + timedelta(days=delivery_days)
    
    # Создаем QR-код для заказа
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr_data = f"Заказ #{random.randint(1000, 9999)} - {user_addresses[user_id]}"
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    qr_image = qr.make_image(fill_color="black", back_color="white")
    bio = BytesIO()
    qr_image.save(bio, 'PNG')
    bio.seek(0)
    
    # Отправляем информацию о заказе
    order_info = (
        f"✅ Заказ создан на Wildberries!\n\n"
        f"Товар: {data['item_name']}\n"
        f"Сумма: {data['price']}₽\n"
        f"Пункт выдачи: {user_addresses[user_id]}\n\n"
        f"📅 Примерная дата доставки: {delivery_date.strftime('%d.%m.%Y')}\n\n"
        f"⬇️ Ваш QR-код для получения заказа:"
    )
    
    await bot.send_message(
        callback_query.from_user.id,
        order_info
    )
    
    await bot.send_photo(
        callback_query.from_user.id,
        types.InputFile(bio, filename='qr_code.png'),
        caption="Покажите этот QR-код на пункте выдачи Wildberries"
    )

# Обработчики настроек
@dp.callback_query_handler(lambda c: c.data == 'set_pickup_point')
async def process_set_pickup(callback_query: types.CallbackQuery, state: FSMContext):
    await bot.answer_callback_query(callback_query.id)
    await OrderState.waiting_for_address.set()
    
    await bot.send_message(
        callback_query.from_user.id,
        "📍 Укажите адрес пункта выдачи Wildberries:\n\n"
        "Вы можете отправить геолокацию или ввести адрес вручную.",
        reply_markup=get_address_keyboard()
    )

@dp.callback_query_handler(lambda c: c.data == 'send_location', state=OrderState.waiting_for_address)
async def process_send_location(callback_query: types.CallbackQuery, state: FSMContext):
    await bot.answer_callback_query(callback_query.id)
    await bot.send_message(
        callback_query.from_user.id,
        "Пожалуйста, отправьте вашу геолокацию через кнопку 📍 в меню attachments"
    )

@dp.callback_query_handler(lambda c: c.data == 'manual_address', state=OrderState.waiting_for_address)
async def process_manual_address(callback_query: types.CallbackQuery, state: FSMContext):
    await bot.answer_callback_query(callback_query.id)
    await bot.send_message(
        callback_query.from_user.id,
        "Введите адрес пункта выдачи Wildberries в текстовом формате:"
    )

@dp.callback_query_handler(lambda c: c.data == 'back_to_settings')
async def process_back_to_settings(callback_query: types.CallbackQuery, state: FSMContext):
    await state.finish()
    await bot.answer_callback_query(callback_query.id)
    await settings(callback_query.message)

@dp.message_handler(content_types=['location'], state=OrderState.waiting_for_address)
async def handle_location(message: types.Message, state: FSMContext):
    location = message.location
    address = f"Координаты: {location.latitude}, {location.longitude}"
    
    user_addresses[message.from_user.id] = address
    await state.finish()
    
    await message.answer(
        f"✅ Адрес пункта выдачи сохранен!\n\n{address}",
        reply_markup=get_main_keyboard()
    )

@dp.message_handler(state=OrderState.waiting_for_address)
async def handle_manual_address(message: types.Message, state: FSMContext):
    address = message.text
    
    user_addresses[message.from_user.id] = address
    await state.finish()
    
    await message.answer(
        f"✅ Адрес пункта выдачи сохранен!\n\n{address}",
        reply_markup=get_main_keyboard()
    )

async def main():
    await dp.start_polling()

if __name__ == '__main__':
    asyncio.run(main())