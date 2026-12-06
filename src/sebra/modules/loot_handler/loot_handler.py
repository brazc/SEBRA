
from .models.loot_item import LootItem
from pathlib import Path
import csv

ITEM_TABLE = Path(__file__).resolve().parent.joinpath("./data/items")

class LootHandler:
    def __init__(self):
        self.instance_items: list[LootItem] = []
        self.items: list[LootItem] = []
        self.ignored_items: list[LootItem] = []

        self.__load_items()

    def __load_items(self):
        item_table = ITEM_TABLE
        item_list = []

        with item_table.open() as f:
            reader = csv.reader(f)
            for row in reader:
                item_list.append(LootItem(id=row[0], name=row[1]))

        self.instance_items = item_list[:3]
        self.ignored_items = item_list[-13:]
        self.items = item_list[3:-13]

