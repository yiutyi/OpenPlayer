//! Built-in IPTV channel list (83 RTP multicast streams) as an OpenPlayer plugin.
//! Clicking a channel asks the host to open its stream URL.
use openplayer_plugin_sdk::{
    Component as C, NativePage, PageItem, PageLayout, PlaybackContext, ViewCommand, ViewEvent,
    ViewRequest, ViewResponse, export_plugin, export_view,
};

const CHANNELS: &[(&str, &str)] = &[
    ("4K超清影视", "rtp://225.1.1.156:5002"),
    ("4k搜狐", "rtp://225.1.2.190:5002"),
    ("CHC动作电影", "rtp://225.1.1.215:5002"),
    ("CHC高清电影", "rtp://225.1.1.214:5002"),
    ("CHC家庭影院高清", "rtp://225.1.1.213:5002"),
    ("CCTV1", "rtp://225.1.1.92:5002"),
    ("CCTV13", "rtp://225.1.2.193:5002"),
    ("CCTV2", "rtp://225.1.1.133:5002"),
    ("CCTV3", "rtp://225.1.1.158:5002"),
    ("CCTV4", "rtp://225.1.1.150:5002"),
    ("CCTV5", "rtp://225.1.1.160:5002"),
    ("CCTV5+ HD", "rtp://225.1.1.121:5002"),
    ("CCTV6", "rtp://225.1.1.195:5002"),
    ("CCTV7", "rtp://225.1.1.138:5002"),
    ("CCTV8", "rtp://225.1.1.196:5002"),
    ("CCTV9", "rtp://225.1.1.119:5002"),
    ("CCTV10", "rtp://225.1.1.140:5002"),
    ("CCTV11", "rtp://225.1.2.192:5002"),
    ("CCTV12", "rtp://225.1.1.142:5002"),
    ("CCTV14", "rtp://225.1.1.144:5002"),
    ("CCTV15", "rtp://225.1.2.194:5002"),
    ("CCTV16", "rtp://225.1.2.237:5002"),
    ("CCTV17", "rtp://225.1.2.52:5002"),
    ("安徽卫视", "rtp://225.1.1.127:5002"),
    ("北京卫视", "rtp://225.1.1.113:5002"),
    ("东方财经", "rtp://225.1.1.247:5002"),
    ("广东卫视", "rtp://225.1.1.116:5002"),
    ("广西卫视", "rtp://225.1.2.81:5002"),
    ("贵州卫视", "rtp://225.1.2.28:5002"),
    ("海南卫视", "rtp://225.1.2.82:5002"),
    ("河北卫视", "rtp://225.1.2.27:5002"),
    ("河南卫视", "rtp://225.1.2.61:5002"),
    ("辽宁卫视", "rtp://225.1.1.154:5002"),
    ("黑龙江卫视", "rtp://225.1.1.115:5002"),
    ("湖北卫视", "rtp://225.1.1.147:5002"),
    ("湖南卫视", "rtp://225.1.1.114:5002"),
    ("吉林卫视", "rtp://225.1.2.26:5002"),
    ("江苏卫视", "rtp://225.1.1.126:5002"),
    ("江西卫视", "rtp://225.1.2.29:5002"),
    ("三沙卫视", "rtp://225.1.1.182:5002"),
    ("上海卫视", "rtp://225.1.2.31:5002"),
    ("四川卫视", "rtp://225.1.1.123:5002"),
    ("深圳卫视", "rtp://225.1.1.117:5002"),
    ("浙江卫视", "rtp://225.1.1.112:5002"),
    ("重庆卫视", "rtp://225.1.1.155:5002"),
    ("金鹰纪实HD", "rtp://225.1.1.124:5002"),
    ("剧集", "rtp://225.1.1.157:5002"),
    ("剧集1", "rtp://225.1.2.122:5002"),
    ("剧集2", "rtp://225.1.2.123:5002"),
    ("金鹰卡通", "rtp://225.1.2.236:5002"),
    ("动漫秀场", "rtp://225.1.1.134:5002"),
    ("乐游", "rtp://225.1.1.145:5002"),
    ("咪咕视频", "rtp://225.1.1.169:5002"),
    ("体育", "rtp://225.1.2.1:5002"),
    ("文物宝库", "rtp://225.1.2.105:5002"),
    ("武术世界", "rtp://225.1.2.129:5002"),
    ("游戏风云", "rtp://225.1.1.135:5002"),
    ("生活时尚", "rtp://225.1.1.143:5002"),
    ("纪实人文", "rtp://225.1.2.25:5002"),
    ("都市剧场", "rtp://225.1.1.146:5002"),
    ("法制天地", "rtp://225.1.1.237:5002"),
    ("欢笑剧场", "rtp://225.1.1.152:5002"),
    ("精彩影视", "rtp://225.1.1.141:5002"),
    ("金色学堂", "rtp://225.1.1.236:5002"),
    ("天津新闻", "rtp://225.1.1.130:5002"),
    ("天津文艺", "rtp://225.1.1.131:5002"),
    ("天津影视", "rtp://225.1.1.149:5002"),
    ("天津都市", "rtp://225.1.1.128:5002"),
    ("天津体育", "rtp://225.1.1.122:5002"),
    ("天津教育", "rtp://225.1.1.129:5002"),
    ("天津蓟州", "rtp://225.1.1.82:5002"),
    ("CCTV兵器", "rtp://225.1.2.166:5002"),
    ("CCTV地理", "rtp://225.1.2.171:5002"),
    ("CCTV风云", "rtp://225.1.2.174:5002"),
    ("CCTV怀旧", "rtp://225.1.2.173:5002"),
    ("CCTV剧场", "rtp://225.1.2.175:5002"),
    ("CCTV时尚", "rtp://225.1.2.172:5002"),
    ("CCTV台球", "rtp://225.1.2.170:5002"),
    ("CCTV网球", "rtp://225.1.2.169:5002"),
    ("CCTV文化", "rtp://225.1.2.177:5002"),
    ("CCTV音乐", "rtp://225.1.2.176:5002"),
    ("CCTV指南", "rtp://225.1.2.167:5002"),
    ("CCTV足球", "rtp://225.1.2.168:5002"),
];

fn invoke(index: u32, _: PlaybackContext) -> Option<u32> {
    (index == 0).then_some(0)
}

fn render(request: ViewRequest) -> ViewResponse {
    let chinese = request.language().starts_with("zh");
    let mut response = ViewResponse::default();
    let items = CHANNELS
        .iter()
        .enumerate()
        .map(|(index, (name, url))| PageItem {
            id: format!("ch-{index}"),
            title: (*name).to_owned(),
            detail: (*url).to_owned(),
            image: None,
            page: None,
            progress: 0,
            badge: String::new(),
            play: None,
        })
        .collect();
    response.components.push(C::Page {
        page: NativePage {
            page: "channels".into(),
            title: if chinese { "电视频道" } else { "TV Channels" }.into(),
            layout: PageLayout::List {},
            offset: 0,
            total: CHANNELS.len() as u32,
            items,
        },
    });
    if let ViewEvent::Click { id } = &request.event
        && let Some(url) = id
            .strip_prefix("ch-")
            .and_then(|index| index.parse::<usize>().ok())
            .and_then(|index| CHANNELS.get(index))
            .map(|(_, url)| *url)
    {
        response.command = Some(ViewCommand::PlayStream { url: url.to_owned() });
    }
    response
}

export_plugin!(invoke);
export_view!(render);
