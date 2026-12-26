import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Image, StyleSheet, Text, TouchableOpacity, View, useWindowDimensions } from 'react-native';
import { useTranslation } from 'react-i18next';
import type { ScoreInfo } from './scores';

const MAX_SCORE_WIDTH = 900;
const SIDE_PADDING = 32;
// Used until the real image size is known (a typical portrait score page).
const DEFAULT_ASPECT = 1.4;

const ScorePage = ({ uri, width }: { uri: string; width: number }) => {
	const { t } = useTranslation();
	const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
	const [aspect, setAspect] = useState(DEFAULT_ASPECT);
	const [attempt, setAttempt] = useState(0);

	useEffect(() => {
		setStatus('loading');
	}, [uri]);

	const source = { uri: attempt > 0 ? `${uri}${uri.includes('?') ? '&' : '?'}r=${attempt}` : uri };

	if (status === 'error') {
		return (
			<View style={[styles.errorBox, { width }]}>
				<Text style={styles.errorText}>{t('songDetail.scoreOffline')}</Text>
				<TouchableOpacity
					style={styles.retryButton}
					accessibilityRole="button"
					onPress={() => {
						setStatus('loading');
						setAttempt((n) => n + 1);
					}}
				>
					<Text style={styles.retryText}>{t('songDetail.retry')}</Text>
				</TouchableOpacity>
			</View>
		);
	}

	return (
		<View style={{ width, height: width * aspect, backgroundColor: '#fff' }}>
			<Image
				source={source}
				style={{ width, height: width * aspect }}
				resizeMode="contain"
				accessibilityLabel={t('songDetail.notes')}
				onLoad={(event: any) => {
					const src = event?.nativeEvent?.source ?? event?.nativeEvent;
					if (src?.width && src?.height) {
						setAspect(src.height / src.width);
					}
					setStatus('ready');
				}}
				onError={() => setStatus('error')}
			/>
			{status === 'loading' ? (
				<View style={styles.loading} pointerEvents="none">
					<ActivityIndicator color="#6d3549" />
				</View>
			) : null}
		</View>
	);
};

// When info.lyricsBelow is set the images are notes only, so the edition's own verses are passed in and shown below.
const ScoreView = ({ info, lyrics }: { info: ScoreInfo; lyrics?: React.ReactNode }) => {
	const { t } = useTranslation();
	const { width: windowWidth } = useWindowDimensions();
	const width = Math.min(MAX_SCORE_WIDTH, Math.max(200, windowWidth - SIDE_PADDING));

	return (
		<View style={styles.wrap}>
			{info.fromFrench ? <Text style={styles.caption}>{t('songDetail.scoreFromFrench')}</Text> : null}
			{info.lyricsBelow ? <Text style={styles.caption}>{t('songDetail.scoreNotesOnly')}</Text> : null}
			{info.urls.map((uri) => (
				<ScorePage key={uri} uri={uri} width={width} />
			))}
			{info.lyricsBelow && lyrics ? <View style={styles.lyricsBelow}>{lyrics}</View> : null}
		</View>
	);
};

const styles = StyleSheet.create({
	wrap: { alignItems: 'center', paddingVertical: 8, gap: 12 },
	lyricsBelow: { alignSelf: 'stretch', marginTop: 8 },
	caption: { fontSize: 12, fontStyle: 'italic', color: '#6b6b6b', textAlign: 'center' },
	loading: { ...StyleSheet.absoluteFillObject, alignItems: 'center', justifyContent: 'center' },
	errorBox: {
		alignItems: 'center',
		justifyContent: 'center',
		padding: 24,
		gap: 12,
		borderRadius: 12,
		backgroundColor: '#f6f1f2',
	},
	errorText: { fontSize: 14, color: '#6d3549', textAlign: 'center' },
	retryButton: { paddingHorizontal: 18, paddingVertical: 8, borderRadius: 999, backgroundColor: '#6d3549' },
	retryText: { color: '#fff', fontWeight: '600' },
});

export default ScoreView;
