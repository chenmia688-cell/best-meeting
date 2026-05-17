"""
高德 MCP 客户端模块
连接远端 MCP Server 并调用地图服务
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from utils.logger import mcp_logger


class AmapMCPClient:
    """高德 MCP 客户端"""
    
    def __init__(self, config: dict, storage_dir: Path):
        """
        初始化高德 MCP 客户端
        
        Args:
            config: 配置字典
            storage_dir: 存储目录（用于保存 MCP 调用日志）
        """
        self.api_key = config.get("AMAP_API_KEY")
        self.mcp_url = config.get("AMAP_MCP_URL")
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(exist_ok=True)
        
        # 如果没有提供完整 MCP URL，则使用 API Key 构建
        if not self.mcp_url:
            if not self.api_key or self.api_key == "your_amap_api_key_here":
                raise ValueError("请在 .env 文件中配置 AMAP_API_KEY 或 AMAP_MCP_URL")
            self.mcp_url = f"https://mcp.amap.com/mcp?key={self.api_key}"
        
        self.default_city = config.get("AMAP_GEOCODE_DEFAULT_CITY", "北京")
        
        # 调用链记录
        self.call_chain = None
        
        mcp_logger.info(f"🗺️  高德 MCP 客户端初始化成功")
        mcp_logger.info(f"MCP URL Host: https://mcp.amap.com/mcp")
        mcp_logger.info(f"默认城市: {self.default_city}")
    
    def _start_call_chain(self, request_id: str):
        """开始新的调用链"""
        self.call_chain = {
            "request_id": request_id,
            "mcp_url_host": "https://mcp.amap.com/mcp",
            "mcp_enabled": True,
            "default_city": self.default_city,
            "started_at": datetime.now().isoformat(),
            "steps": []
        }
    
    def _add_step(self, name: str, **kwargs):
        """添加步骤到调用链"""
        if self.call_chain:
            step = {
                "name": name,
                "timestamp": datetime.now().isoformat(),
                **kwargs
            }
            self.call_chain["steps"].append(step)
    
    def _save_call_chain(self) -> str:
        """保存调用链到文件"""
        if self.call_chain:
            self.call_chain["finished_at"] = datetime.now().isoformat()
            
            filename = f"{self.call_chain['request_id']}_mcp_chain.json"
            filepath = self.storage_dir / filename
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.call_chain, f, ensure_ascii=False, indent=2)
            
            mcp_logger.success(f"✓ MCP 调用链已保存: {filename}")
            return str(filepath)
        return None
    
    async def geocode(self, address: str, city: Optional[str] = None) -> Dict[str, Any]:
        """
        地址转经纬度（地理编码）
        
        Args:
            address: 地址
            city: 城市名称（可选，默认使用配置的默认城市）
            
        Returns:
            {
                "lng": 经度,
                "lat": 纬度,
                "formatted_address": "格式化地址",
                "level": "精度等级",
                "raw": 原始响应
            }
        """
        city = city or self.default_city
        request_id = f"geocode_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        mcp_logger.info(f"🔍 开始地理编码: {address} (城市: {city})")
        self._start_call_chain(request_id)
        
        try:
            async with streamable_http_client(self.mcp_url) as streams:
                # 注意：使用 *_ 接收可能的额外返回值，避免 SDK 升级后解包失败
                read_stream, write_stream, *_ = streams
                
                async with ClientSession(read_stream, write_stream) as session:
                    # 1. Initialize
                    mcp_logger.info("📡 正在初始化 MCP 会话...")
                    await session.initialize()
                    self._add_step("initialize", success=True, error=None)
                    mcp_logger.success("✓ MCP 会话初始化成功")
                    
                    # 2. List Tools
                    mcp_logger.info("📋 正在获取可用工具列表...")
                    tools_result = await session.list_tools()
                    tool_names = [tool.name for tool in tools_result.tools]
                    self._add_step(
                        "list_tools",
                        success=True,
                        tools=tool_names,
                        raw_preview={"tool_count": len(tool_names)}
                    )
                    mcp_logger.success(f"✓ 获取到 {len(tool_names)} 个工具")
                    mcp_logger.info(f"可用工具: {', '.join(tool_names[:5])}...")
                    
                    # 3. 验证工具是否存在
                    if "maps_geo" not in tool_names:
                        error_msg = f"MCP 服务不支持 maps_geo 工具。可用工具: {tool_names}"
                        mcp_logger.error(error_msg)
                        self._add_step("call_tool", success=False, error=error_msg)
                        self._save_call_chain()
                        raise ValueError(error_msg)
                    
                    # 4. Call Tool
                    mcp_logger.info(f"🔧 调用工具: maps_geo")
                    arguments = {"address": address, "city": city}
                    mcp_logger.info(f"参数: {arguments}")
                    
                    result = await session.call_tool("maps_geo", arguments=arguments)
                    
                    # 记录调用结果
                    result_dict = result.model_dump() if hasattr(result, 'model_dump') else dict(result)
                    self._add_step(
                        "call_tool",
                        tool="maps_geo",
                        arguments_preview=arguments,
                        success=True,
                        raw_preview={
                            "content_count": len(result_dict.get("content", [])),
                            "keys": list(result_dict.keys())
                        }
                    )
                    
                    # 5. 解析结果
                    normalized = self._parse_geocode_result(result_dict, address, city)
                    
                    self.call_chain["normalized_result"] = normalized
                    self.call_chain["fallback_used"] = False
                    
                    mcp_logger.success(f"✓ 地理编码成功:")
                    mcp_logger.info(f"  - 地址: {normalized.get('formatted_address')}")
                    mcp_logger.info(f"  - 坐标: ({normalized.get('lng')}, {normalized.get('lat')})")
                    mcp_logger.info(f"  - 精度: {normalized.get('level')}")
                    
                    # 保存调用链
                    self._save_call_chain()
                    
                    return normalized
        
        except Exception as e:
            error_msg = f"地理编码失败: {str(e)}"
            mcp_logger.error(error_msg)
            if self.call_chain:
                self._add_step("error", success=False, error=error_msg)
                self._save_call_chain()
            raise
    
    def _parse_geocode_result(self, result: dict, address: str, city: str) -> Dict[str, Any]:
        """
        解析地理编码结果
        
        Args:
            result: MCP 返回的原始结果
            address: 查询的地址
            city: 查询的城市
            
        Returns:
            归一化的结果
        """
        mcp_logger.info("🔍 正在解析地理编码结果...")
        
        # 尝试从 content 字段提取
        content = result.get("content", [])
        if not content:
            mcp_logger.error("返回结果为空")
            raise ValueError(f"地理编码返回空结果。原始结果: {result}")
        
        # 获取第一个结果
        first_content = content[0]
        
        # 尝试解析 JSON
        if hasattr(first_content, 'text'):
            data_str = first_content.text
        elif isinstance(first_content, dict):
            data_str = first_content.get("text", "")
        else:
            data_str = str(first_content)
        
        try:
            data = json.loads(data_str)
        except json.JSONDecodeError:
            mcp_logger.error(f"JSON 解析失败，原始数据: {data_str[:200]}")
            raise ValueError(f"无法解析地理编码结果: {data_str[:200]}")
        
        # 兼容 MCP 和 REST 两种格式
        # MCP 格式: results[]
        # REST 格式: geocodes[]
        results = data.get("results") or data.get("geocodes") or []
        
        if not results:
            mcp_logger.warning(f"未找到地理编码结果。返回的顶层 keys: {list(data.keys())}")
            raise ValueError(f"地址 '{address}' 在城市 '{city}' 中未找到编码结果")
        
        # 如果有多个候选，优先选择匹配城市的结果
        selected = results[0]
        if len(results) > 1:
            mcp_logger.warning(f"⚠ 找到 {len(results)} 个候选地址，使用第一个")
            for r in results:
                if city in r.get("formatted_address", ""):
                    selected = r
                    mcp_logger.info(f"选择匹配城市的结果: {r.get('formatted_address')}")
                    break
        
        # 提取经纬度
        location = selected.get("location", "")
        if isinstance(location, str):
            lng, lat = map(float, location.split(","))
        else:
            lng = float(location.get("lng") or location.get("longitude"))
            lat = float(location.get("lat") or location.get("latitude"))
        
        return {
            "lng": lng,
            "lat": lat,
            "formatted_address": selected.get("formatted_address", address),
            "level": selected.get("level", "unknown"),
            "raw": selected
        }
    
    async def regeocode(self, lng: float, lat: float) -> Dict[str, Any]:
        """
        坐标转地址（逆地理编码）
        
        Args:
            lng: 经度
            lat: 纬度
            
        Returns:
            地址信息
        """
        location_str = f"{lng},{lat}"
        request_id = f"regeo_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        mcp_logger.info(f"🔍 开始逆地理编码: ({lng}, {lat})")
        self._start_call_chain(request_id)
        
        try:
            async with streamable_http_client(self.mcp_url) as streams:
                read_stream, write_stream, *_ = streams
                
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    self._add_step("initialize", success=True, error=None)
                    
                    tools_result = await session.list_tools()
                    tool_names = [tool.name for tool in tools_result.tools]
                    self._add_step("list_tools", success=True, tools=tool_names)
                    
                    if "maps_regeocode" not in tool_names:
                        error_msg = f"MCP 服务不支持 maps_regeocode 工具"
                        mcp_logger.error(error_msg)
                        self._add_step("call_tool", success=False, error=error_msg)
                        self._save_call_chain()
                        raise ValueError(error_msg)
                    
                    mcp_logger.info(f"🔧 调用工具: maps_regeocode")
                    arguments = {"location": location_str}
                    mcp_logger.info(f"参数: {arguments}")
                    
                    result = await session.call_tool("maps_regeocode", arguments=arguments)
                    
                    result_dict = result.model_dump() if hasattr(result, 'model_dump') else dict(result)
                    self._add_step(
                        "call_tool",
                        tool="maps_regeocode",
                        arguments_preview=arguments,
                        success=True,
                        raw_preview={"content_count": len(result_dict.get("content", []))}
                    )
                    
                    # 解析结果
                    content = result_dict.get("content", [])
                    mcp_logger.info(f"📋 逆地理编码原始返回: content 数量 = {len(content)}")
                    
                    if content:
                        first_content = content[0]
                        
                        # 处理不同的返回格式
                        if isinstance(first_content, dict):
                            # 字典格式：{'type': 'text', 'text': '...'}
                            data_str = first_content.get('text', '')
                        elif hasattr(first_content, 'text'):
                            # 对象格式：有 text 属性
                            data_str = first_content.text
                        else:
                            data_str = str(first_content)
                        
                        mcp_logger.info(f"📋 原始数据（前500字符）: {data_str[:500]}")
                        
                        try:
                            data = json.loads(data_str)
                            mcp_logger.info(f"📋 JSON 解析成功，顶层 keys: {list(data.keys())}")
                        except json.JSONDecodeError as e:
                            mcp_logger.error(f"❌ JSON 解析失败: {e}")
                            mcp_logger.error(f"原始数据: {data_str}")
                            raise
                        
                        # 提取地址信息
                        regeocode_info = data.get("regeocode", {})
                        if not regeocode_info:
                            mcp_logger.warning(f"⚠ 返回结果中没有 'regeocode' 字段，可用 keys: {list(data.keys())}")
                        
                        formatted_address = regeocode_info.get("formatted_address", "")
                        
                        mcp_logger.success(f"✓ 逆地理编码成功: {formatted_address}")
                        
                        self._save_call_chain()
                        return {
                            "formatted_address": formatted_address,
                            "regeocode": regeocode_info
                        }
                    else:
                        mcp_logger.error("❌ 返回的 content 为空")
                        raise ValueError("逆地理编码返回空结果")
        
        except Exception as e:
            import traceback
            error_msg = f"逆地理编码失败: {str(e)}"
            mcp_logger.error(error_msg)
            mcp_logger.error(f"完整错误堆栈:\n{traceback.format_exc()}")
            if self.call_chain:
                self._add_step("error", success=False, error=error_msg)
                self._save_call_chain()
            raise
    
    async def search_nearby_pois(
        self,
        lng: float,
        lat: float,
        keywords: str = "餐厅|咖啡厅|商场",
        radius: int = 1000
    ) -> List[Dict[str, Any]]:
        """
        搜索周边 POI
        
        Args:
            lng: 经度
            lat: 纬度
            keywords: 搜索关键词（多个用|分隔）
            radius: 搜索半径（米）
            
        Returns:
            POI 列表
        """
        location_str = f"{lng},{lat}"
        request_id = f"search_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        mcp_logger.info(f"🔍 开始搜索周边 POI: ({lng}, {lat})")
        mcp_logger.info(f"关键词: {keywords}, 半径: {radius}米")
        self._start_call_chain(request_id)
        
        try:
            async with streamable_http_client(self.mcp_url) as streams:
                read_stream, write_stream, *_ = streams
                
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    self._add_step("initialize", success=True, error=None)
                    
                    tools_result = await session.list_tools()
                    tool_names = [tool.name for tool in tools_result.tools]
                    self._add_step("list_tools", success=True, tools=tool_names)
                    
                    if "maps_around_search" not in tool_names:
                        mcp_logger.warning("⚠ MCP 服务不支持 maps_around_search，跳过 POI 搜索")
                        self._save_call_chain()
                        return []
                    
                    mcp_logger.info(f"🔧 调用工具: maps_around_search")
                    arguments = {
                        "location": location_str,
                        "keywords": keywords,
                        "radius": radius
                    }
                    mcp_logger.info(f"参数: {arguments}")
                    
                    result = await session.call_tool("maps_around_search", arguments=arguments)
                    
                    result_dict = result.model_dump() if hasattr(result, 'model_dump') else dict(result)
                    self._add_step(
                        "call_tool",
                        tool="maps_around_search",
                        arguments_preview=arguments,
                        success=True,
                        raw_preview={"content_count": len(result_dict.get("content", []))}
                    )
                    
                    # 解析结果
                    content = result_dict.get("content", [])
                    mcp_logger.info(f"📋 POI 搜索原始返回: content 数量 = {len(content)}")
                    
                    if content:
                        first_content = content[0]
                        
                        # 处理不同的返回格式
                        if isinstance(first_content, dict):
                            # 字典格式：{'type': 'text', 'text': '...'}
                            data_str = first_content.get('text', '')
                        elif hasattr(first_content, 'text'):
                            # 对象格式：有 text 属性
                            data_str = first_content.text
                        else:
                            data_str = str(first_content)
                        
                        mcp_logger.info(f"📋 原始数据（前500字符）: {data_str[:500]}")
                        
                        try:
                            data = json.loads(data_str)
                            mcp_logger.info(f"📋 JSON 解析成功，顶层 keys: {list(data.keys())}")
                        except json.JSONDecodeError as e:
                            mcp_logger.error(f"❌ JSON 解析失败: {e}")
                            mcp_logger.error(f"原始数据: {data_str}")
                            raise
                        
                        # 提取 POI 列表
                        pois = data.get("pois", [])
                        
                        if not pois:
                            mcp_logger.warning(f"⚠ 返回结果中没有 'pois' 字段或为空，可用 keys: {list(data.keys())}")
                        
                        mcp_logger.success(f"✓ 找到 {len(pois)} 个周边 POI")
                        
                        # 只返回前 5 个
                        top_pois = []
                        for poi in pois[:5]:
                            top_pois.append({
                                "name": poi.get("name", ""),
                                "type": poi.get("type", ""),
                                "address": poi.get("address", ""),
                                "location": poi.get("location", ""),
                                "distance": poi.get("distance", "")
                            })
                            mcp_logger.info(f"  - {poi.get('name')} ({poi.get('type')}) - {poi.get('distance')}米")
                        
                        self._save_call_chain()
                        return top_pois
                    else:
                        mcp_logger.warning("⚠ 返回的 content 为空")
                        self._save_call_chain()
                        return []
        
        except Exception as e:
            import traceback
            error_msg = f"搜索周边 POI 失败: {str(e)}"
            mcp_logger.warning(error_msg)
            mcp_logger.warning(f"完整错误堆栈:\n{traceback.format_exc()}")
            if self.call_chain:
                self._add_step("error", success=False, error=error_msg)
                self._save_call_chain()
            return []
    
    async def calculate_meeting_point(
        self,
        location_a: str,
        location_b: str,
        city: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        计算两人的相遇地点推荐
        
        Args:
            location_a: 第一个地址
            location_b: 第二个地址
            city: 城市名称
            
        Returns:
            推荐结果
        """
        city = city or self.default_city
        request_id = f"meeting_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        mcp_logger.info(f"🎯 开始计算相遇地点:")
        mcp_logger.info(f"  - 地址A: {location_a}")
        mcp_logger.info(f"  - 地址B: {location_b}")
        mcp_logger.info(f"  - 城市: {city}")
        
        # 1. 获取两个地址的坐标
        geo_a = await self.geocode(location_a, city)
        geo_b = await self.geocode(location_b, city)
        
        # 2. 计算中点（简单平均）
        mid_lng = (geo_a["lng"] + geo_b["lng"]) / 2
        mid_lat = (geo_a["lat"] + geo_b["lat"]) / 2
        
        mcp_logger.info(f"📍 中点坐标: ({mid_lng}, {mid_lat})")
        
        # 3. 获取中点的地址信息（逆地理编码）
        try:
            mid_address_info = await self.regeocode(mid_lng, mid_lat)
            mid_address = mid_address_info.get("formatted_address", "中点位置")
            mcp_logger.info(f"📍 中点地址: {mid_address}")
        except Exception as e:
            mcp_logger.warning(f"⚠ 获取中点地址失败: {e}")
            mid_address = "中点位置"
        
        # 4. 搜索中点附近的 POI（推荐相遇地点）
        try:
            pois = await self.search_nearby_pois(
                mid_lng, mid_lat,
                keywords="餐厅|咖啡厅|商场|地铁站",
                radius=1000
            )
        except Exception as e:
            mcp_logger.warning(f"⚠ 搜索周边 POI 失败: {e}")
            pois = []
        
        # 5. 构建推荐结果
        if pois:
            # 如果找到了 POI，推荐第一个
            recommended_poi = pois[0]
            meeting_point = {
                "name": recommended_poi["name"],
                "type": recommended_poi["type"],
                "address": recommended_poi["address"],
                "coordinates": {
                    "lng": float(recommended_poi["location"].split(",")[0]) if recommended_poi.get("location") else mid_lng,
                    "lat": float(recommended_poi["location"].split(",")[1]) if recommended_poi.get("location") else mid_lat
                },
                "distance_from_midpoint": recommended_poi.get("distance", "0"),
                "reason": f"距离中点 {recommended_poi.get('distance', '0')}米，交通便利"
            }
            mcp_logger.success(f"✓ 推荐相遇地点: {recommended_poi['name']}")
        else:
            # 如果没找到 POI，返回中点地址
            meeting_point = {
                "name": mid_address,
                "address": mid_address,
                "coordinates": {"lng": mid_lng, "lat": mid_lat},
                "reason": "两地中点，距离平衡"
            }
            mcp_logger.info(f"📍 使用中点地址作为推荐")
        
        result = {
            "location_a": {
                "name": location_a,
                "address": geo_a["formatted_address"],
                "coordinates": {"lng": geo_a["lng"], "lat": geo_a["lat"]}
            },
            "location_b": {
                "name": location_b,
                "address": geo_b["formatted_address"],
                "coordinates": {"lng": geo_b["lng"], "lat": geo_b["lat"]}
            },
            "meeting_point": meeting_point,
            "nearby_alternatives": pois[1:4] if len(pois) > 1 else [],  # 备选方案
            "city": city
        }
        
        mcp_logger.success(f"✓ 相遇地点计算完成")
        
        return result
