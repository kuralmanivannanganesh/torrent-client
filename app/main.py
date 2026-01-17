import sys
import struct
import socket 
import bencodepy
import json
import random

import requests
from hashlib import sha1
import os
from enum import Enum


def decode_bencode(bencoded_value, is_utf_8 = False):
    if is_utf_8:
        bc = bencodepy.Bencode(encoding="utf-8")
        return bc.decode(bencoded_value)
    else:
        return bencodepy.decode(bencoded_value)

def encode_bencode(value):
    return bencodepy.encode(value)

def _bytes_to_str(data):
    if isinstance(data, bytes):
        return data.decode()
    
def read_bencoded_file(file_path):
    metadata = bencodepy.Bencode().read(file_path)
    return metadata

def decode_to_str(bencoded_value):
    return json.dumps(decode_bencode(bencoded_value=bencoded_value, is_utf_8=True), default=_bytes_to_str)

class Digest(Enum):
    DEFAULT = 1
    HEXA = 2

class Torrent_Parser():
    def __init__(self, torrent_file):
        self.file_path = torrent_file
        self._parse_torrent_file()
        
    def _parse_torrent_file(self):
        self.torrent_file = read_bencoded_file(self.file_path)
        self.meta_info = self.torrent_file.get(b'info')
        self.tracker_url = self.torrent_file.get(b'announce')
        self.length = self.meta_info.get(b'length')

    def get_meta_info(self):
        return self.meta_info
    
    def get_tracker_url(self):
        return self.tracker_url.decode('utf-8')
    
    def get_length(self):
        return self.length
    
    def get_piece_length(self):
        return self.meta_info.get(b'piece length')
    
    def get_pieces(self):

        pieces = self.meta_info.get(b'pieces')
        hex_pieces = pieces.hex()
        pieces_list = [hex_pieces[i:i+40]for i in range(0, len(hex_pieces), 40)]
        return pieces_list
    
    def get_info_hash(self, digest = Digest.DEFAULT ):
        bencoded_info = encode_bencode(self.meta_info)
        self.info_hash = sha1(bencoded_info)
        match digest:
            case Digest.DEFAULT:
                return self.info_hash.digest()
            case Digest.HEXA:
                return self.info_hash.hexdigest()
            
    def get_tracker_response(self):
        query_params = {
            "info_hash": self.get_info_hash(),
            "peer_id" : "abvfjgngndkflorkfjtn",
            "port": 6881,
            "uploaded": 0,
            "downloaded": 0,
            "left": self.get_length(),
            "compact": 1
        }
        response = requests.get(self.get_tracker_url(), params=query_params)
        return decode_bencode(response.content)
    
    def get_peers(self):
        peers = self.get_tracker_response()[b"peers"]
        peers_addr = []
        for i in range(0, len(peers), 6):
            ip = ".".join(str(b) for b in peers[i : i + 4])
            port = struct.unpack("!H", peers[i + 4 : i + 6])[0]
            peers_addr.append(f"{ip}:{port}")
        return peers_addr

def build_handshake(info_hash: bytes, peer_id: bytes):
    """
    Docstring for build_handshake
    
    :param info_hash: Description
    :type info_hash: bytes
    :param peer_id: Description
    :type peer_id: bytes
    """
    pstr = b"BitTorrent protocol"
    pstrlen = struct.pack("!B", len(pstr))
    reserved = b"\x00" * 8
    handshake = pstrlen + pstr + reserved + info_hash + peer_id
    return handshake




def main():
    command = sys.argv[1]

    # You can use print statements as follows for debugging, they'll be visible when running tests.
    print("Logs from your program will appear here!", file=sys.stderr)

    if command == "decode":
        bencoded_value = sys.argv[2].encode()
        print(decode_to_str(bencoded_value=bencoded_value))


    elif command == "info":
        filepath = sys.argv[2]
        try:
            os.path.exists(filepath)
            filepath = os.path.abspath(filepath)
        except:
            raise NotImplementedError(f"File not found")
        
        torr_parser = Torrent_Parser(filepath)
        
        print("Tracker URL:", torr_parser.get_tracker_url())
        print("Length:", torr_parser.get_length())
        print(f"Info Hash: {torr_parser.get_info_hash(digest=Digest.HEXA)}")
        print(f"Piece Length: {torr_parser.get_piece_length()}")
        print(f"Piece Hashes: \n{"\n".join(torr_parser.get_pieces())}")


    elif command == "peers":
        filepath = sys.argv[2]
        try:
            os.path.exists(filepath)
            filepath = os.path.abspath(filepath)
        except:
            raise NotImplementedError(f"File not found")
        torr_parser = Torrent_Parser(filepath)          
        for peer in torr_parser.get_peers():
            print(f"Peer: {peer}")


    elif command == "handshake":
        filepath = sys.argv[2]
        try:
            os.path.exists(filepath)
            filepath = os.path.abspath(filepath)
        except:
            raise NotImplementedError(f"File not found")
        torr_parser = Torrent_Parser(filepath)

        addr = sys.argv[3].split(":")
        peer_ip, peer_port = addr[0], int(addr[1])
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((peer_ip, peer_port))

        
        peer_id_prefix = b"-PC0001-"                       
        peer_id_random = bytes([random.randint(0, 255) for _ in range(12)])
        peer_id = peer_id_prefix + peer_id_random 
        info_hash = torr_parser.get_info_hash()
        hand_shake = build_handshake(info_hash=info_hash, peer_id=peer_id)
        sock.sendall(hand_shake)

        response = sock.recv(68)
        
        peer_id = response[48:68]
        print(f"Peer ID: {peer_id.hex()}")

    
    else:
        raise NotImplementedError(f"Unknown command {command}")


if __name__ == "__main__":
    main()
