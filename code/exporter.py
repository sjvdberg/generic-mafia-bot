import shelve 
import pickle

def export():
    with shelve.open("savedata") as db:
            data = dict(db)

    with open("mydb_export.json", "w") as f:
        pickle.dump(data, f)


def importdata():
     
    with open("mydb_export.json") as f:
        data = pickle.load(f)

    with shelve.open("savedata") as db:
        for key, value in data.items():
            db[key] = value
     




export()